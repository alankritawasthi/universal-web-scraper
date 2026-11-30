
from contextlib import closing
import pytest
import sqlite3
import json

import backend.database as database_module


# ==========================================
# DATABASE TEST SETUP
# ==========================================

@pytest.fixture
def temporary_database(tmp_path, monkeypatch):
    """
    Create a temporary database for testing.
    The actual project database remains untouched.
    """

    test_db_path = tmp_path / "test_scraper.db"

    monkeypatch.setattr(
        database_module,
        "DB_PATH",
        test_db_path
    )

    database_module.initialize_database()

    return test_db_path


# ==========================================
# DATABASE INITIALIZATION TEST
# ==========================================

def test_initialize_database(temporary_database):
    """Database table should be created successfully."""

    with closing(sqlite3.connect(temporary_database)) as connection:

        cursor = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            AND name='scraping_history'
        """)

        result = cursor.fetchone()

    assert result is not None
    assert result[0] == "scraping_history"


# ==========================================
# SAVE SCRAPING HISTORY TEST
# ==========================================

def test_save_scrape(temporary_database):
    """Scraped website information should be saved."""

    data = {
        "title": "Test Website",
        "headings": ["Welcome"],
        "paragraphs": ["This is a test."]
    }

    record_id = database_module.save_scrape(
        "https://example.com",
        data
    )

    assert record_id is not None
    assert record_id > 0

    with closing(sqlite3.connect(temporary_database)) as connection:

        row = connection.execute("""
            SELECT url, title
            FROM scraping_history
            WHERE id = ?
        """, (record_id,)).fetchone()

    assert row == (
        "https://example.com",
        "Test Website"
    )


# ==========================================
# GET ALL HISTORY TEST
# ==========================================

def test_get_all_history(temporary_database):
    """All saved scraping records should be retrieved."""

    database_module.save_scrape(
        "https://example.com",
        {"title": "Example Website"}
    )

    database_module.save_scrape(
        "https://books.toscrape.com",
        {"title": "Books Website"}
    )

    history = database_module.get_all_history()

    assert len(history) == 2

    assert history[0]["title"] == "Books Website"
    assert history[1]["title"] == "Example Website"


# ==========================================
# GET HISTORY BY ID TESTS
# ==========================================

def test_get_history_by_id(temporary_database):
    """A specific record should be retrieved with its data."""

    data = {
        "title": "Example Website",
        "headings": ["Main Heading"],
        "paragraphs": ["Test paragraph"]
    }

    record_id = database_module.save_scrape(
        "https://example.com",
        data
    )

    result = database_module.get_history_by_id(record_id)

    assert result is not None
    assert result["id"] == record_id
    assert result["url"] == "https://example.com"
    assert result["title"] == "Example Website"

    assert result["scraped_data"] == data


def test_get_history_by_invalid_id(temporary_database):
    """A nonexistent record should return None."""

    result = database_module.get_history_by_id(9999)

    assert result is None


# ==========================================
# DELETE HISTORY TESTS
# ==========================================

def test_delete_history(temporary_database):
    """An existing history record should be deleted."""

    record_id = database_module.save_scrape(
        "https://example.com",
        {"title": "Example Website"}
    )

    result = database_module.delete_history(record_id)

    assert result is True

    deleted_record = database_module.get_history_by_id(
        record_id
    )

    assert deleted_record is None


def test_delete_nonexistent_history(temporary_database):
    """Deleting a nonexistent record should return False."""

    result = database_module.delete_history(9999)

    assert result is False

# ==========================================
# 8. DATABASE EDGE-CASE TESTS
# ==========================================

def test_save_scrape_with_empty_data(temporary_database):

    record_id = database_module.save_scrape(
        "https://example.com",
        {}
    )

    result = database_module.get_history_by_id(record_id)

    assert result is not None
    assert result["url"] == "https://example.com"
    assert result["title"] == ""
    assert result["scraped_data"] == {}


def test_save_scrape_preserves_unicode(temporary_database):

    sample_data = {
        "title": "नमस्ते दुनिया",
        "paragraphs": ["こんにちは", "Hello 🌍"]
    }

    record_id = database_module.save_scrape(
        "https://example.com",
        sample_data
    )

    result = database_module.get_history_by_id(record_id)

    assert result["scraped_data"] == sample_data


def test_history_returns_newest_record_first(temporary_database):

    first_id = database_module.save_scrape(
        "https://first.example.com",
        {"title": "First"}
    )

    second_id = database_module.save_scrape(
        "https://second.example.com",
        {"title": "Second"}
    )

    history = database_module.get_all_history()

    assert history[0]["id"] == second_id
    assert history[1]["id"] == first_id