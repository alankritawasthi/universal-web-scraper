
import os
from contextlib import contextmanager
import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(
    os.environ.get(
        "SCRAPER_DB_PATH",
        str(BASE_DIR / "database" / "scraper.db")
    )
)


@contextmanager
def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    try:
        yield connection

    finally:
        connection.close()


def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS scraping_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                title TEXT,
                scraped_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()


def save_scrape(url, data):

    with get_connection() as connection:

        cursor = connection.execute("""
            INSERT INTO scraping_history
            (url, title, scraped_data)
            VALUES (?, ?, ?)
        """, (
            url,
            data.get("title", ""),
            json.dumps(data, ensure_ascii=False)
        ))

        connection.commit()

        return cursor.lastrowid


def get_all_history():

    with get_connection() as connection:

        connection.row_factory = sqlite3.Row

        rows = connection.execute("""
            SELECT id, url, title, created_at
            FROM scraping_history
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_history_by_id(record_id):

    with get_connection() as connection:

        connection.row_factory = sqlite3.Row

        row = connection.execute("""
            SELECT *
            FROM scraping_history
            WHERE id = ?
        """, (record_id,)).fetchone()

        if row is None:
            return None

        result = dict(row)
        result["scraped_data"] = json.loads(result["scraped_data"])

        return result



    
def delete_history(record_id):

    with get_connection() as connection:

        cursor = connection.execute("""
            DELETE FROM scraping_history
            WHERE id = ?
        """, (record_id,))

        connection.commit()

        return cursor.rowcount > 0

