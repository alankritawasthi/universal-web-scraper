
import json
import pytest

from backend.app import app
import backend.routes as routes


# ==========================================
# TEST CLIENT
# ==========================================

@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


# ==========================================
# HOME PAGE TESTS
# ==========================================

def test_home_page_loads(client):

    response = client.get("/")

    assert response.status_code == 200
    assert b"<!doctype html>" in response.data.lower()


def test_home_page_static_assets_load(client):

    css_response = client.get("/style.css")
    js_response = client.get("/script.js")

    assert css_response.status_code == 200
    assert js_response.status_code == 200


# ==========================================
# 1. SINGLE-PAGE SCRAPING API
# ==========================================

def test_scrape_rejects_invalid_url(client):

    response = client.post(
        "/api/scrape",
        json={"url": "invalid-url"}
    )

    assert response.status_code == 400
    assert response.json["success"] is False
    assert response.json["error_type"] == "invalid_url"


def test_scrape_success(client, monkeypatch):

    sample_data = {
        "title": "Example Website",
        "headings": ["Welcome"],
        "paragraphs": ["Hello World"]
    }

    monkeypatch.setattr(
        routes,
        "fetch_website",
        lambda url: "<html></html>"
    )

    monkeypatch.setattr(
        routes,
        "extract_data",
        lambda html, url: sample_data
    )

    monkeypatch.setattr(
        routes,
        "save_scrape",
        lambda url, data: 101
    )

    response = client.post(
        "/api/scrape",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["id"] == 101
    assert response.json["data"]["title"] == "Example Website"


def test_scrape_handles_website_fetch_error(client, monkeypatch):

    def mock_fetch(url):
        raise routes.WebsiteFetchError(
            "Website unavailable",
            status_code=403
        )

    monkeypatch.setattr(
        routes,
        "fetch_website",
        mock_fetch
    )

    response = client.post(
        "/api/scrape",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 502
    assert response.json["success"] is False
    assert response.json["error_type"] == "website_fetch_error"
    assert response.json["upstream_status"] == 403


# ==========================================
# 2. SINGLE-PAGE EXPORT API
# ==========================================

def test_export_rejects_unsupported_format(client):

    response = client.post(
        "/api/export",
        json={
            "format": "pdf",
            "data": {"title": "Example"}
        }
    )

    assert response.status_code == 400
    assert response.json["error"] == "Unsupported export format"


def test_export_rejects_invalid_data(client):

    response = client.post(
        "/api/export",
        json={
            "format": "json",
            "data": ["invalid"]
        }
    )

    assert response.status_code == 400


def test_export_json_success(client):

    sample_data = {
        "title": "Example Website",
        "headings": ["Welcome"]
    }

    response = client.post(
        "/api/export",
        json={
            "format": "json",
            "data": sample_data
        }
    )

    assert response.status_code == 200
    assert response.mimetype == "application/json"

    exported_data = json.loads(
        response.get_data(as_text=True)
    )

    assert exported_data["title"] == "Example Website"


# ==========================================
# 3. MULTI-PAGE CRAWLING API
# ==========================================

def test_crawl_rejects_invalid_url(client):

    response = client.post(
        "/api/crawl",
        json={"url": "invalid-url"}
    )

    assert response.status_code == 400
    assert response.json["success"] is False


def test_crawl_rejects_invalid_max_pages(client):

    response = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": 50
        }
    )

    assert response.status_code == 400


def test_crawl_success(client, monkeypatch):

    sample_results = [
        {
            "url": "https://example.com",
            "data": {"title": "Example Website"}
        }
    ]

    monkeypatch.setattr(
        routes,
        "crawl_website",
        lambda url, max_pages=5: sample_results
    )

    response = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": 5
        }
    )

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["total_pages"] == 1


# ==========================================
# 4. SCRAPING HISTORY API
# ==========================================

def test_get_all_history(client, monkeypatch):

    sample_history = [
        {
            "id": 1,
            "url": "https://example.com",
            "title": "Example Website"
        }
    ]

    monkeypatch.setattr(
        routes,
        "get_all_history",
        lambda: sample_history
    )

    response = client.get("/api/history")

    assert response.status_code == 200
    assert response.json["success"] is True
    assert len(response.json["history"]) == 1


def test_get_history_details_success(client, monkeypatch):

    sample_record = {
        "id": 1,
        "url": "https://example.com",
        "title": "Example Website",
        "scraped_data": {"title": "Example Website"}
    }

    monkeypatch.setattr(
        routes,
        "get_history_by_id",
        lambda record_id: sample_record
    )

    response = client.get("/api/history/1")

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["record"]["id"] == 1


def test_get_history_details_not_found(client, monkeypatch):

    monkeypatch.setattr(
        routes,
        "get_history_by_id",
        lambda record_id: None
    )

    response = client.get("/api/history/999")

    assert response.status_code == 404
    assert response.json["success"] is False


# ==========================================
# 5. DELETE HISTORY API
# ==========================================

def test_delete_history_success(client, monkeypatch):

    monkeypatch.setattr(
        routes,
        "delete_history",
        lambda record_id: True
    )

    response = client.delete("/api/history/1")

    assert response.status_code == 200
    assert response.json["success"] is True


def test_delete_history_not_found(client, monkeypatch):

    monkeypatch.setattr(
        routes,
        "delete_history",
        lambda record_id: False
    )

    response = client.delete("/api/history/999")

    assert response.status_code == 404
    assert response.json["success"] is False


# ==========================================
# 6. LIVE CRAWLING (SSE) API
# ==========================================

def test_crawl_stream_rejects_invalid_url(client):

    response = client.post(
        "/api/crawl/stream",
        json={"url": "invalid-url"}
    )

    assert response.status_code == 400


def test_crawl_stream_success(client, monkeypatch):

    def mock_crawler(url, max_pages=5, progress_callback=None):

        if progress_callback:
            progress_callback({
                "event": "crawl_started",
                "pages_scraped": 0
            })

            progress_callback({
                "event": "crawl_completed",
                "pages_scraped": 1
            })

        return []

    monkeypatch.setattr(
        routes,
        "crawl_website",
        mock_crawler
    )

    response = client.post(
        "/api/crawl/stream",
        json={
            "url": "https://example.com",
            "max_pages": 5
        }
    )

    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"

    response_text = response.get_data(as_text=True)

    assert "crawl_started" in response_text
    assert "crawl_completed" in response_text


def test_crawl_stream_handles_background_error(client, monkeypatch):

    def mock_crawler(
        url,
        max_pages=5,
        progress_callback=None
    ):
        raise RuntimeError("Crawler stream failed")

    monkeypatch.setattr(
        routes,
        "crawl_website",
        mock_crawler
    )

    response = client.post(
        "/api/crawl/stream",
        json={
            "url": "https://example.com",
            "max_pages": 5
        },
        buffered=True
    )

    response_text = response.data.decode("utf-8")

    assert response.status_code == 200
    assert "crawl_error" in response_text
    assert "Crawler stream failed" in response_text


# ==========================================
# 7. MULTI-PAGE EXPORT API
# ==========================================

def test_crawl_export_json_success(client):

    sample_pages = [
        {
            "url": "https://example.com",
            "data": {
                "title": "Example Website",
                "headings": ["Welcome"]
            }
        }
    ]

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "json",
            "pages": sample_pages
        }
    )

    assert response.status_code == 200
    assert response.mimetype == "application/json"


def test_crawl_export_handles_excel_error(client, monkeypatch):

    def raise_excel_error(*args, **kwargs):
        raise Exception("Excel export failed")

    monkeypatch.setattr(
        routes.pd,
        "ExcelWriter",
        raise_excel_error
    )

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "xlsx",
            "pages": [
                {
                    "url": "https://example.com",
                    "data": {
                        "title": "Example Website"
                    }
                }
            ]
        }
    )

    assert response.status_code == 500
    assert response.json["error"] == "Excel export failed"


def test_crawl_export_rejects_empty_pages(client):

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "json",
            "pages": []
        }
    )

    assert response.status_code == 400


# ==========================================
# 8. COMPLETE SINGLE-PAGE EXCEL EXPORT
# ==========================================

def test_export_excel_success(client):

    sample_data = {
        "title": "Example Website",
        "headings": ["Welcome"],
        "links": [
            {
                "text": "Home",
                "url": "https://example.com"
            }
        ],
        "paragraphs": ["Hello World"],
        "tables": [],
        "images": [],
        "metadata": {
            "description": "Example description",
            "keywords": "example, test"
        }
    }

    response = client.post(
        "/api/export/excel",
        json={
            "url": "https://example.com",
            "data": sample_data
        }
    )

    assert response.status_code == 200

    assert (
        response.mimetype
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"


def test_export_excel_rejects_empty_data(client):

    response = client.post(
        "/api/export/excel",
        json={"data": {}}
    )

    assert response.status_code == 400


# ==========================================
# 9. ADVANCED API EDGE-CASE TESTS
# ==========================================

def test_scrape_rejects_missing_url(client):

    response = client.post(
        "/api/scrape",
        json={}
    )

    assert response.status_code == 400
    assert response.json["success"] is False


def test_crawl_rejects_missing_url(client):

    response = client.post(
        "/api/crawl",
        json={}
    )

    assert response.status_code == 400
    assert response.json["success"] is False


def test_crawl_rejects_non_numeric_max_pages(client):

    response = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": "five"
        }
    )

    assert response.status_code == 400


def test_stream_rejects_missing_url(client):

    response = client.post(
        "/api/crawl/stream",
        json={}
    )

    assert response.status_code == 400


def test_export_rejects_missing_format(client):

    response = client.post(
        "/api/export",
        json={
            "data": {"title": "Example"}
        }
    )

    assert response.status_code == 400


def test_excel_export_rejects_missing_data(client):

    response = client.post(
        "/api/export/excel",
        json={}
    )

    assert response.status_code == 400


# ==========================================
# 10. SERVER ERROR HANDLING TESTS
# ==========================================

def test_scrape_handles_extraction_error(client, monkeypatch):

    monkeypatch.setattr(
        routes,
        "fetch_website",
        lambda url: "<html></html>"
    )

    def mock_extraction_error(html, url):
        raise RuntimeError("Extraction failed")

    monkeypatch.setattr(
        routes,
        "extract_data",
        mock_extraction_error
    )

    response = client.post(
        "/api/scrape",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 500
    assert response.json["success"] is False
    assert response.json["error_type"] == "internal_error"


def test_crawl_handles_internal_error(client, monkeypatch):

    def mock_crawler(url, max_pages=5):
        raise RuntimeError("Crawler failed")

    monkeypatch.setattr(
        routes,
        "crawl_website",
        mock_crawler
    )

    response = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": 5
        }
    )

    assert response.status_code == 500
    assert response.json["success"] is False


def test_crawl_export_handles_invalid_structure(client):

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "csv",
            "pages": ["invalid-page"]
        }
    )

    assert response.status_code == 500
    assert response.json["success"] is False


# ==========================================
# 11. SINGLE-PAGE EXPORT TESTS
# ==========================================

def test_export_csv_success(client):

    response = client.post(
        "/api/export",
        json={
            "format": "csv",
            "data": {
                "title": "Example Website",
                "headings": ["Home", "About"],
                "links": [
                    {
                        "text": "Google",
                        "url": "https://google.com"
                    }
                ],
                "paragraphs": ["First paragraph"]
            }
        }
    )

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert b"Example Website" in response.data
    assert b"Google" in response.data
    assert b"First paragraph" in response.data


def test_export_xlsx_success(client):

    response = client.post(
        "/api/export",
        json={
            "format": "xlsx",
            "data": {
                "title": "Example Website",
                "headings": ["Home", "About"],
                "links": [
                    {
                        "text": "Google",
                        "url": "https://google.com"
                    }
                ],
                "paragraphs": ["First paragraph"]
            }
        }
    )

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"
    assert len(response.data) > 0


# ==========================================
# 12. MULTI-PAGE EXPORT TESTS
# ==========================================

def test_crawl_export_csv_success(client):

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "csv",
            "pages": [
                {
                    "url": "https://example.com",
                    "data": {
                        "title": "Example Website",
                        "headings": ["Home"],
                        "paragraphs": ["Example paragraph"],
                        "links": [
                            {
                                "text": "Google",
                                "url": "https://google.com"
                            }
                        ]
                    }
                },
                {
                    "url": "https://books.toscrape.com",
                    "data": {
                        "title": "Books Website",
                        "headings": ["Books"],
                        "paragraphs": ["Book paragraph"],
                        "links": []
                    }
                }
            ]
        }
    )

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert b"Example Website" in response.data
    assert b"Books Website" in response.data
    assert b"Google" in response.data


def test_crawl_export_xlsx_success(client):

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "xlsx",
            "pages": [
                {
                    "url": "https://example.com",
                    "data": {
                        "title": "Example Website",
                        "headings": ["Home"],
                        "paragraphs": ["Example paragraph"],
                        "links": [
                            {
                                "text": "Google",
                                "url": "https://google.com"
                            }
                        ],
                        "images": [
                            {
                                "url": "https://example.com/image.jpg",
                                "alt": "Example image"
                            }
                        ],
                        "tables": [
                            {
                                "headers": ["Name", "Age"],
                                "rows": [["John", "25"]]
                            }
                        ]
                    }
                }
            ]
        }
    )

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"
    assert len(response.data) > 0


# ==========================================
# 13. COMPLETE EXCEL EXPORT TEST
# ==========================================

def test_excel_export_with_tables_and_images(client):

    response = client.post(
        "/api/export/excel",
        json={
            "url": "https://example.com",
            "data": {
                "title": "Example Website",
                "headings": ["Home", "About"],
                "links": [
                    {
                        "text": "Google",
                        "url": "https://google.com"
                    }
                ],
                "paragraphs": ["Example paragraph"],
                "tables": [
                    {
                        "headers": ["Name", "Age"],
                        "rows": [
                            ["John", "25"],
                            ["Alice", "22"]
                        ]
                    }
                ],
                "images": [
                    {
                        "url": "https://example.com/image.jpg",
                        "alt": "Example image"
                    }
                ],
                "metadata": {
                    "description": "Example description",
                    "keywords": "scraper, testing"
                }
            }
        }
    )

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"
    assert len(response.data) > 0


# ==========================================
# 14. EXCEL EXPORT DIRECT PAYLOAD TESTS
# ==========================================

def test_excel_export_direct_payload_with_metadata(client):

    response = client.post(
        "/api/export/excel",
        json={
            "url": "https://example.com",
            "title": "Direct Payload Website",
            "headings": ["Home", "Services"],
            "links": [
                {
                    "text": "Google",
                    "url": "https://google.com"
                }
            ],
            "paragraphs": ["Direct payload test paragraph"],
            "tables": [],
            "images": [],
            "metadata": {
                "description": "Direct payload description",
                "keywords": "testing, scraper"
            }
        }
    )

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"
    assert len(response.data) > 0


def test_excel_export_direct_payload_minimal(client):

    response = client.post(
        "/api/export/excel",
        json={
            "url": "https://example.com",
            "title": "Direct Payload Website",
            "headings": ["Home", "Contact"],
            "links": [
                {
                    "text": "Google",
                    "url": "https://google.com"
                }
            ],
            "paragraphs": [
                "This is a direct payload test."
            ]
        }
    )

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )

    assert response.data[:2] == b"PK"


# ==========================================
# 15. EXCEL EXPORT ERROR HANDLING TEST
# ==========================================

def test_excel_export_handles_internal_error(client, monkeypatch):

    def raise_workbook_error():
        raise Exception("Excel generation failed")

    monkeypatch.setattr(
        "backend.routes.Workbook",
        raise_workbook_error
    )

    response = client.post(
        "/api/export/excel",
        json={
            "url": "https://example.com",
            "data": {
                "title": "Example Website",
                "headings": ["Home"]
            }
        }
    )

    assert response.status_code == 500
    assert response.is_json


# ==========================================
# 16. CRAWL EXPORT UNSUPPORTED FORMAT TEST
# ==========================================

def test_crawl_export_rejects_unsupported_format(client):

    response = client.post(
        "/api/export/crawl",
        json={
            "format": "pdf",
            "pages": [
                {
                    "url": "https://example.com",
                    "title": "Example Website",
                    "headings": [],
                    "paragraphs": [],
                    "links": []
                }
            ]
        }
    )

    assert response.status_code == 400
    assert response.is_json


# ==========================================
# 17. CRAWL MAX PAGES RANGE VALIDATION TEST
# ==========================================

def test_crawl_rejects_max_pages_out_of_range(client):

    response_low = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": 0
        }
    )

    assert response_low.status_code == 400

    response_high = client.post(
        "/api/crawl",
        json={
            "url": "https://example.com",
            "max_pages": 21
        }
    )

    assert response_high.status_code == 400


# ==========================================
# 18. STREAM CRAWL MAX PAGES VALIDATION TEST
# ==========================================

def test_stream_crawl_rejects_max_pages_out_of_range(client):

    response_low = client.post(
        "/api/crawl/stream",
        json={
            "url": "https://example.com",
            "max_pages": 0
        }
    )

    assert response_low.status_code == 400

    response_high = client.post(
        "/api/crawl/stream",
        json={
            "url": "https://example.com",
            "max_pages": 21
        }
    )

    assert response_high.status_code == 400


# ==========================================
# 19. STREAM CRAWL NON-NUMERIC MAX PAGES TEST
# ==========================================

def test_stream_crawl_rejects_non_numeric_max_pages(client):

    response = client.post(
        "/api/crawl/stream",
        json={
            "url": "https://example.com",
            "max_pages": "abc"
        }
    )

    assert response.status_code == 400
    assert response.is_json
