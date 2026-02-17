import json
import os
from typing import Dict, List, Set, Tuple
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from pymongo import MongoClient, errors

BASE_URL = "http://quotes.toscrape.com/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; Task2Scraper/1.0)"
}


# -----------------------------
# Scraping helpers
# -----------------------------
def fetch_soup(url: str) -> BeautifulSoup:
    """Download page and return BeautifulSoup object with basic error handling."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return BeautifulSoup(r.text, "lxml")
    except requests.RequestException as e:
        raise RuntimeError(f"Failed to fetch {url}: {e}")


def parse_quote_block(quote_div) -> Tuple[dict, str]:
    """
    Parse one quote block and return:
      - quote dict {tags, author, quote}
      - author details page url (relative)
    """
    text = quote_div.select_one(".text").get_text(strip=True)
    author = quote_div.select_one(".author").get_text(strip=True)
    tags = [t.get_text(strip=True) for t in quote_div.select(".tags .tag")]

    author_href = quote_div.select_one("a[href^='/author/']")["href"]

    quote_obj = {
        "tags": tags,
        "author": author,
        "quote": text,
    }
    return quote_obj, author_href


def parse_author_page(author_url: str) -> dict:
    """Parse author page into required JSON structure."""
    soup = fetch_soup(author_url)

    fullname = soup.select_one(".author-title").get_text(strip=True)
    born_date = soup.select_one(".author-born-date").get_text(strip=True)
    born_location = soup.select_one(".author-born-location").get_text(strip=True)
    description = soup.select_one(".author-description").get_text(strip=True)

    return {
        "fullname": fullname,
        "born_date": born_date,
        "born_location": born_location,
        "description": description,
    }


def scrape_all() -> Tuple[List[dict], List[dict]]:
    """
    Scrape all quotes across all pages and all authors mentioned in quotes.
    Returns (quotes_list, authors_list).
    """
    quotes: List[dict] = []
    author_links: Set[str] = set()

    next_url = BASE_URL

    while next_url:
        soup = fetch_soup(next_url)
        quote_divs = soup.select(".quote")

        for qdiv in quote_divs:
            qobj, author_href = parse_quote_block(qdiv)
            quotes.append(qobj)
            author_links.add(urljoin(BASE_URL, author_href))

        next_btn = soup.select_one("li.next a")
        if next_btn:
            next_url = urljoin(BASE_URL, next_btn["href"])
        else:
            next_url = None

    # Scrape authors (unique)
    authors: List[dict] = []
    for aurl in sorted(author_links):
        try:
            authors.append(parse_author_page(aurl))
        except RuntimeError as e:
            print(f"[WARN] author page skipped: {e}")

    return quotes, authors


# -----------------------------
# JSON I/O
# -----------------------------
def save_json(path: str, data) -> None:
    """Save JSON with utf-8 and pretty formatting."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# -----------------------------
# MongoDB Atlas import
# -----------------------------
def get_mongo() -> Tuple[MongoClient, str]:
    load_dotenv()
    uri = os.getenv("MONGODB_URI")
    db_name = os.getenv("DB_NAME", "quotes_db")
    if not uri:
        raise ValueError("MONGODB_URI not set in .env")
    return MongoClient(uri), db_name


def import_to_mongo(authors: List[dict], quotes: List[dict]) -> None:
    """
    Create collections authors and quotes and import JSON data.
    Adds unique indexes to avoid duplicates on re-run:
      - authors.fullname unique
      - quotes.quote unique (text of quote)
    """
    client, db_name = get_mongo()
    db = client[db_name]

    col_authors = db["authors"]
    col_quotes = db["quotes"]  # якщо потрібно "qoutes" — змінимо

    try:
        # Indexes (safe to call multiple times)
        col_authors.create_index("fullname", unique=True)
        col_quotes.create_index("quote", unique=True)

        # Upsert authors by fullname
        for a in authors:
            col_authors.update_one(
                {"fullname": a["fullname"]},
                {"$set": a},
                upsert=True
            )

        # Upsert quotes by quote text
        for q in quotes:
            col_quotes.update_one(
                {"quote": q["quote"]},
                {"$set": q},
                upsert=True
            )

        print(f"Imported/updated: authors={len(authors)}, quotes={len(quotes)} into DB '{db_name}'.")
    except errors.PyMongoError as e:
        raise RuntimeError(f"MongoDB import failed: {e}")
    finally:
        client.close()


# -----------------------------
# Main
# -----------------------------
def main():
    print("Scraping quotes.toscrape.com ...")
    quotes, authors = scrape_all()

    print(f"Scraped: quotes={len(quotes)}, authors={len(authors)}")

    # Save JSON files with exact names from task
    save_json("quotes.json", quotes)
    save_json("authors.json", authors)

    print("Saved: quotes.json, authors.json")

    # Import to MongoDB Atlas
    print("Importing to MongoDB Atlas ...")
    import_to_mongo(authors, quotes)
    print("Done.")


if __name__ == "__main__":
    main()
