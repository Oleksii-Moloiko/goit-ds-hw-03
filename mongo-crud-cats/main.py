import os
from typing import List, Optional

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError


# -----------------------------
# Конфігурація та підключення
# -----------------------------
def get_collection() -> Collection:
    """
    Повертає MongoDB collection, використовуючи змінні оточення з .env.
    Працює як з MongoDB Atlas, так і з локальним MongoDB.
    """
    load_dotenv()

    mongo_uri = os.getenv("MONGODB_URI")
    db_name = os.getenv("DB_NAME", "cat_db")
    collection_name = os.getenv("COLLECTION_NAME", "cats")

    if not mongo_uri:
        raise ValueError("MONGODB_URI не задано. Додай його в .env")

    client = MongoClient(mongo_uri)
    db = client[db_name]
    return db[collection_name]


# -----------------------------
# Допоміжні функції
# -----------------------------
def print_cat(doc: dict) -> None:
    """Акуратно друкує документ кота."""
    print("-" * 50)
    print(f"_id: {doc.get('_id')}")
    print(f"name: {doc.get('name')}")
    print(f"age: {doc.get('age')}")
    print(f"features: {doc.get('features')}")
    print("-" * 50)


# -----------------------------
# CREATE (додатково, корисно)
# -----------------------------
def create_cat(collection: Collection, name: str, age: int, features: List[str]) -> None:
    """
    Створює документ кота у колекції.
    Якщо кіт з таким ім'ям вже існує — не створює дубль.
    """
    try:
        existing = collection.find_one({"name": name})
        if existing:
            print(f"Кіт з ім'ям '{name}' вже існує. Створення пропущено.")
            return

        doc = {"name": name, "age": age, "features": features}
        result = collection.insert_one(doc)
        print(f"Додано кота. _id = {result.inserted_id}")
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося створити кота: {e}")


# -----------------------------
# READ
# -----------------------------
def get_all_cats(collection: Collection) -> None:
    """Виводить всі записи з колекції."""
    try:
        docs = list(collection.find({}))
        if not docs:
            print("Колекція порожня.")
            return

        for doc in docs:
            print_cat(doc)
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося отримати всі записи: {e}")


def get_cat_by_name(collection: Collection, name: str) -> None:
    """Шукає кота за ім'ям і виводить інформацію."""
    try:
        doc = collection.find_one({"name": name})
        if not doc:
            print(f"Кота з ім'ям '{name}' не знайдено.")
            return
        print_cat(doc)
    except PyMongoError as e:
        print(f"[MongoDB error] Помилка читання: {e}")


# -----------------------------
# UPDATE
# -----------------------------
def update_cat_age(collection: Collection, name: str, new_age: int) -> None:
    """Оновлює вік кота за ім'ям."""
    try:
        result = collection.update_one({"name": name}, {"$set": {"age": new_age}})
        if result.matched_count == 0:
            print(f"Кота з ім'ям '{name}' не знайдено.")
            return
        print(f"Вік кота '{name}' оновлено на {new_age}.")
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося оновити вік: {e}")


def add_cat_feature(collection: Collection, name: str, feature: str) -> None:
    """
    Додає нову характеристику в features за ім'ям.
    $addToSet не дозволяє додавати дублікати.
    """
    try:
        result = collection.update_one({"name": name}, {"$addToSet": {"features": feature}})
        if result.matched_count == 0:
            print(f"Кота з ім'ям '{name}' не знайдено.")
            return
        if result.modified_count == 0:
            print(f"Характеристика вже існує у кота '{name}'.")
            return
        print(f"Додано характеристику коту '{name}': {feature}")
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося додати характеристику: {e}")


# -----------------------------
# DELETE
# -----------------------------
def delete_cat_by_name(collection: Collection, name: str) -> None:
    """Видаляє запис з колекції за ім'ям."""
    try:
        result = collection.delete_one({"name": name})
        if result.deleted_count == 0:
            print(f"Кота з ім'ям '{name}' не знайдено.")
            return
        print(f"Кота '{name}' видалено.")
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося видалити кота: {e}")


def delete_all_cats(collection: Collection) -> None:
    """Видаляє всі записи з колекції."""
    try:
        result = collection.delete_many({})
        print(f"Видалено записів: {result.deleted_count}")
    except PyMongoError as e:
        print(f"[MongoDB error] Не вдалося видалити всі записи: {e}")


# -----------------------------
# CLI меню
# -----------------------------
def read_int(prompt: str) -> int:
    """Безпечне читання int з консолі."""
    while True:
        raw = input(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print("Введи ціле число.")


def seed_if_empty(collection: Collection) -> None:
    """
    Додає приклад (barsik), якщо колекція пуста.
    Це допоможе швидко протестити CRUD.
    """
    try:
        if collection.count_documents({}) == 0:
            create_cat(
                collection,
                name="barsik",
                age=3,
                features=["ходить в капці", "дає себе гладити", "рудий"],
            )
    except PyMongoError as e:
        print(f"[MongoDB error] Seed помилка: {e}")


def main() -> None:
    try:
        collection = get_collection()
    except Exception as e:
        print(f"Не вдалося підключитись: {e}")
        return

    seed_if_empty(collection)

    actions = {
        "1": ("Показати всіх котів", get_all_cats),
        "2": ("Знайти кота за ім'ям", get_cat_by_name),
        "3": ("Оновити вік кота за ім'ям", update_cat_age),
        "4": ("Додати характеристику коту", add_cat_feature),
        "5": ("Видалити кота за ім'ям", delete_cat_by_name),
        "6": ("Видалити всіх котів", delete_all_cats),
        "0": ("Вийти", None),
    }

    while True:
        print("\n=== MongoDB CRUD: Cats ===")
        for key, (title, _) in actions.items():
            print(f"{key}. {title}")

        choice = input("Обери дію: ").strip()

        if choice == "0":
            print("Bye!")
            break

        if choice not in actions:
            print("Невірний вибір.")
            continue

        _, fn = actions[choice]

        # Виклики з параметрами
        if fn == get_all_cats:
            fn(collection)

        elif fn == get_cat_by_name:
            name = input("Введи ім'я кота: ").strip()
            fn(collection, name)

        elif fn == update_cat_age:
            name = input("Введи ім'я кота: ").strip()
            new_age = read_int("Введи новий вік: ")
            fn(collection, name, new_age)

        elif fn == add_cat_feature:
            name = input("Введи ім'я кота: ").strip()
            feature = input("Введи нову характеристику: ").strip()
            fn(collection, name, feature)

        elif fn == delete_cat_by_name:
            name = input("Введи ім'я кота для видалення: ").strip()
            fn(collection, name)

        elif fn == delete_all_cats:
            confirm = input("Точно видалити ВСІ записи? (yes/no): ").strip().lower()
            if confirm == "yes":
                fn(collection)
            else:
                print("Скасовано.")


if __name__ == "__main__":
    main()
