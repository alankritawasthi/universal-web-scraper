
from unittest.mock import Mock
import scrapers.crawler as crawler_module
from scrapers.extractor import extract_data
import pytest
import requests
import scrapers.scraper as scraper_module

from scrapers.scraper import (
    validate_public_url,
    fetch_website,
    WebsiteFetchError
)


# ==========================================
# MOCK RESPONSE CLASS
# ==========================================

class MockResponse:

    def __init__(
        self,
        status_code=200,
        headers=None,
        chunks=None,
        encoding="utf-8"
    ):
        self.status_code = status_code

        self.headers = headers or {
            "Content-Type": "text/html; charset=utf-8"
        }

        self.chunks = chunks or [
            b"<html><title>Test Website</title></html>"
        ]

        self.encoding = encoding
        self.closed = False

    @property
    def is_redirect(self):
        return (
            self.status_code in (301, 302, 303, 307, 308)
            and "Location" in self.headers
        )

    def raise_for_status(self):

        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(
                f"{self.status_code} Error",
                response=self
            )

    def iter_content(self, chunk_size=65536):
        yield from self.chunks

    def close(self):
        self.closed = True


# ==========================================
# HELPER FUNCTION
# ==========================================

def allow_public_url(monkeypatch):
    """Avoid real DNS lookups during fetch tests."""

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: True
    )


# ==========================================
# URL SECURITY TESTS
# ==========================================

def test_valid_public_url(monkeypatch):
    """A public website URL should be allowed."""

    def mock_getaddrinfo(*args, **kwargs):
        return [
            (
                2,
                1,
                6,
                "",
                ("93.184.216.34", 80)
            )
        ]

    monkeypatch.setattr(
        "scrapers.scraper.socket.getaddrinfo",
        mock_getaddrinfo
    )

    result = validate_public_url(
        "http://example.com"
    )

    assert result is True


def test_localhost_is_blocked():
    """Localhost URLs should be blocked."""

    with pytest.raises(WebsiteFetchError):
        validate_public_url("http://localhost")


def test_private_ip_is_blocked(monkeypatch):
    """Private IP addresses should be blocked."""

    def mock_getaddrinfo(*args, **kwargs):
        return [
            (
                2,
                1,
                6,
                "",
                ("192.168.1.1", 80)
            )
        ]

    monkeypatch.setattr(
        "scrapers.scraper.socket.getaddrinfo",
        mock_getaddrinfo
    )

    with pytest.raises(WebsiteFetchError):
        validate_public_url("http://example.com")


def test_invalid_protocol_is_blocked():
    """FTP and other unsupported protocols should be blocked."""

    with pytest.raises(WebsiteFetchError):
        validate_public_url("ftp://example.com")


def test_non_standard_port_is_blocked():
    """Non-standard ports should be blocked."""

    with pytest.raises(WebsiteFetchError):
        validate_public_url("http://example.com:8080")


def test_credentials_in_url_are_blocked():
    """URLs containing usernames and passwords should be blocked."""

    with pytest.raises(WebsiteFetchError):
        validate_public_url(
            "https://user:password@example.com"
        )


# ==========================================
# WEBSITE FETCHING TESTS
# ==========================================

def test_fetch_website_returns_html(monkeypatch):
    """Successful HTML response should return webpage content."""

    allow_public_url(monkeypatch)

    response = MockResponse()

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: response
    )

    html = fetch_website("https://example.com")

    assert "<title>Test Website</title>" in html
    assert response.closed is True


def test_fetch_website_handles_404(monkeypatch):
    """HTTP 404 should raise WebsiteFetchError."""

    allow_public_url(monkeypatch)

    response = MockResponse(status_code=404)

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: response
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert error.value.status_code == 404
    assert response.closed is True


def test_fetch_website_handles_403(monkeypatch):
    """HTTP 403 should raise WebsiteFetchError."""

    allow_public_url(monkeypatch)

    response = MockResponse(status_code=403)

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: response
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert error.value.status_code == 403
    assert response.closed is True


def test_fetch_website_rejects_non_html(monkeypatch):
    """Non-HTML responses should be rejected."""

    allow_public_url(monkeypatch)

    response = MockResponse(
        headers={"Content-Type": "image/png"},
        chunks=[b"fake image data"]
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: response
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert "HTML" in str(error.value)
    assert response.closed is True


def test_fetch_website_rejects_large_response(monkeypatch):
    """Responses exceeding the size limit should be rejected."""

    allow_public_url(monkeypatch)

    monkeypatch.setattr(
        scraper_module,
        "MAX_RESPONSE_SIZE",
        10
    )

    response = MockResponse(
        chunks=[b"a" * 11]
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: response
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert "too large" in str(error.value).lower()
    assert response.closed is True


def test_fetch_website_follows_redirect(monkeypatch):
    """The scraper should follow valid redirects."""

    validated_urls = []

    def mock_validate(url):
        validated_urls.append(url)
        return True

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        mock_validate
    )

    redirect_response = MockResponse(
        status_code=302,
        headers={
            "Location": "/page2",
            "Content-Type": "text/html"
        }
    )

    final_response = MockResponse(
        chunks=[b"<html><title>Redirected Page</title></html>"]
    )

    responses = iter([
        redirect_response,
        final_response
    ])

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: next(responses)
    )

    html = fetch_website("https://example.com")

    assert "Redirected Page" in html
    assert redirect_response.closed is True
    assert final_response.closed is True

    assert validated_urls == [
        "https://example.com",
        "https://example.com/page2"
    ]


def test_fetch_website_blocks_too_many_redirects(monkeypatch):
    """The scraper should stop excessive redirects."""

    allow_public_url(monkeypatch)

    monkeypatch.setattr(
        scraper_module,
        "MAX_REDIRECTS",
        1
    )

    responses = [
        MockResponse(
            status_code=302,
            headers={"Location": "/page2"}
        ),
        MockResponse(
            status_code=302,
            headers={"Location": "/page3"}
        )
    ]

    response_iterator = iter(responses)

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        lambda *args, **kwargs: next(response_iterator)
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert "too many times" in str(error.value).lower()

    assert all(
        response.closed for response in responses
    )


def test_fetch_website_handles_timeout(monkeypatch):
    """The scraper should handle request timeouts."""

    allow_public_url(monkeypatch)

    def mock_get(*args, **kwargs):
        raise requests.exceptions.Timeout(
            "Connection timed out"
        )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        mock_get
    )

    with pytest.raises(WebsiteFetchError) as error:
        fetch_website("https://example.com")

    assert "too long to respond" in str(error.value).lower()


# ==========================================
# HTML EXTRACTOR TESTS
# ==========================================

def test_extracts_website_title():
    """The website title should be extracted correctly."""

    html = """
    <html>
        <head>
            <title>My Test Website</title>
        </head>
    </html>
    """

    result = extract_data(html)

    assert result["title"] == "My Test Website"


def test_extracts_headings():
    """H1, H2 and H3 headings should be extracted."""

    html = """
    <html>
        <body>
            <h1>Main Heading</h1>
            <h2>Sub Heading</h2>
            <h3>Small Heading</h3>
        </body>
    </html>
    """

    result = extract_data(html)

    assert result["headings"] == [
        "Main Heading",
        "Sub Heading",
        "Small Heading"
    ]

    assert result["headings_by_level"]["h1"] == [
        "Main Heading"
    ]

    assert result["headings_by_level"]["h2"] == [
        "Sub Heading"
    ]

    assert result["headings_by_level"]["h3"] == [
        "Small Heading"
    ]


def test_extracts_paragraphs_and_cleans_whitespace():
    """Paragraph text should be extracted and cleaned."""

    html = """
    <html>
        <body>
            <p>
                This is
                a test paragraph.
            </p>

            <script>
                This should not appear.
            </script>
        </body>
    </html>
    """

    result = extract_data(html)

    assert result["paragraphs"] == [
        "This is a test paragraph."
    ]


def test_extracts_links_and_resolves_urls():
    """Links should have their correct absolute URLs."""

    html = """
    <html>
        <body>
            <a href="/about">About Us</a>
            <a href="https://example.com/contact">Contact</a>
            <a href="mailto:test@example.com">Email</a>
            <a href="javascript:void(0)">JavaScript</a>
            <a href="tel:1234567890">Call</a>
        </body>
    </html>
    """

    result = extract_data(
        html,
        base_url="https://example.com"
    )

    assert result["links"] == [
        {
            "text": "About Us",
            "url": "https://example.com/about"
        },
        {
            "text": "Contact",
            "url": "https://example.com/contact"
        }
    ]


def test_extracts_html_tables():
    """Table headers and rows should be extracted."""

    html = """
    <html>
        <body>
            <table>
                <tr>
                    <th>Name</th>
                    <th>Age</th>
                </tr>
                <tr>
                    <td>Rahul</td>
                    <td>22</td>
                </tr>
                <tr>
                    <td>Amit</td>
                    <td>25</td>
                </tr>
            </table>
        </body>
    </html>
    """

    result = extract_data(html)

    assert len(result["tables"]) == 1

    assert result["tables"][0]["headers"] == [
        "Name",
        "Age"
    ]

    assert result["tables"][0]["rows"] == [
        ["Rahul", "22"],
        ["Amit", "25"]
    ]


def test_extracts_images_and_lazy_loading():
    """Images should support normal and lazy-loaded sources."""

    html = """
    <html>
        <body>
            <img src="/images/photo1.jpg" alt="Photo One">

            <img data-src="/images/photo2.jpg"
                 alt="Photo Two">

            <img data-lazy-src="/images/photo3.jpg"
                 alt="Photo Three">
        </body>
    </html>
    """

    result = extract_data(
        html,
        base_url="https://example.com"
    )

    assert len(result["images"]) == 3

    assert result["images"][0] == {
        "url": "https://example.com/images/photo1.jpg",
        "alt": "Photo One"
    }

    assert result["images"][1]["url"] == (
        "https://example.com/images/photo2.jpg"
    )

    assert result["images"][2]["url"] == (
        "https://example.com/images/photo3.jpg"
    )


def test_extracts_seo_metadata():
    """Meta description and keywords should be extracted."""

    html = """
    <html>
        <head>
            <meta name="description"
                  content="This is a test website.">

            <meta name="keywords"
                  content="scraper, python, testing">
        </head>
    </html>
    """

    result = extract_data(html)

    assert result["metadata"]["description"] == (
        "This is a test website."
    )

    assert result["metadata"]["keywords"] == (
        "scraper, python, testing"
    )


def test_extracts_empty_html():
    """Empty HTML should return the expected data structure."""

    result = extract_data("")

    assert result["title"] == ""
    assert result["headings"] == []
    assert result["links"] == []
    assert result["paragraphs"] == []
    assert result["tables"] == []
    assert result["images"] == []

    assert result["metadata"]["description"] == ""
    assert result["metadata"]["keywords"] == ""


# ==========================================
# MULTI-PAGE CRAWLER TESTS
# ==========================================

def test_crawler_scrapes_multiple_pages(monkeypatch):
    """Crawler should scrape multiple pages."""

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        lambda url: "<html><title>Test Page</title></html>"
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        lambda html, url: {
            "title": "Test Page",
            "links": [
                {"url": "https://example.com/page2"}
            ]
        }
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=2
    )

    assert len(results) == 2

    assert results[0]["url"] == "https://example.com"

    assert results[1]["url"] == (
        "https://example.com/page2"
    )


def test_crawler_avoids_duplicate_urls(monkeypatch):
    """Crawler should not scrape the same URL twice."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test",
            "links": [
                {"url": "https://example.com/page2"},
                {"url": "https://example.com/page2"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert scraped_urls.count(
        "https://example.com/page2"
    ) == 1


def test_crawler_stays_within_same_domain(monkeypatch):
    """External domain links should not be crawled."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test",
            "links": [
                {"url": "https://example.com/page2"},
                {"url": "https://google.com/external"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert "https://google.com/external" not in scraped_urls

    assert all(
        "example.com" in url
        for url in scraped_urls
    )


def test_crawler_respects_max_pages(monkeypatch):
    """Crawler should not exceed the maximum page limit."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        page_number = len(scraped_urls)

        return {
            "title": "Test",
            "links": [
                {
                    "url": (
                        f"https://example.com/page{page_number + 1}"
                    )
                }
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=3
    )

    assert len(results) == 3
    assert len(scraped_urls) == 3


def test_crawler_handles_failed_pages(monkeypatch):
    """Crawler should continue after a page fails."""

    def mock_fetch(url):

        if url == "https://example.com":
            raise Exception("Website unavailable")

        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Working Page",
            "links": []
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    progress_events = []

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=5,
        progress_callback=progress_events.append
    )

    assert results == []

    assert any(
        event["event"] == "page_failed"
        for event in progress_events
    )

    assert any(
        event["event"] == "crawl_completed"
        for event in progress_events
    )


def test_crawler_reports_progress(monkeypatch):
    """Crawler should report start, page and completion events."""

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        lambda url: "<html></html>"
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        lambda html, url: {
            "title": "Test Page",
            "links": []
        }
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    progress_events = []

    crawler_module.crawl_website(
        "https://example.com",
        max_pages=1,
        progress_callback=progress_events.append
    )

    event_names = [
        event["event"]
        for event in progress_events
    ]

    assert "crawl_started" in event_names
    assert "page_started" in event_names
    assert "page_completed" in event_names
    assert "crawl_completed" in event_names


def test_crawler_continues_when_progress_callback_fails(monkeypatch):
    """Crawler should continue even if progress reporting fails."""

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        lambda url: "<html></html>"
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        lambda html, url: {
            "title": "Test Page",
            "links": []
        }
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    def failing_callback(event):
        raise Exception("Progress callback failed")

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=1,
        progress_callback=failing_callback
    )

    assert len(results) == 1
    assert results[0]["url"] == "https://example.com"
    assert results[0]["data"]["title"] == "Test Page"


def test_crawler_handles_empty_html(monkeypatch):
    """Crawler should report failure when a page returns empty HTML."""

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        lambda url: ""
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    progress_events = []

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=1,
        progress_callback=progress_events.append
    )

    assert results == []

    assert any(
        event["event"] == "page_failed"
        and event["error"] == "Unable to fetch website content."
        for event in progress_events
    )

    assert any(
        event["event"] == "crawl_completed"
        for event in progress_events
    )


def test_crawler_handles_extraction_failure(monkeypatch):
    """Crawler should report failure if HTML extraction raises an error."""

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        lambda url: "<html></html>"
    )

    def failing_extractor(html, url):
        raise Exception("HTML extraction failed")

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        failing_extractor
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    progress_events = []

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=1,
        progress_callback=progress_events.append
    )

    assert results == []

    assert any(
        event["event"] == "page_failed"
        and event["error"] == "HTML extraction failed"
        for event in progress_events
    )

    assert any(
        event["event"] == "crawl_completed"
        for event in progress_events
    )


def test_crawler_removes_url_fragments(monkeypatch):
    """Crawler should remove fragments and avoid duplicate pages."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test Page",
            "links": [
                {"url": "https://example.com/page2#section1"},
                {"url": "https://example.com/page2#section2"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert len(results) == 2

    assert scraped_urls == [
        "https://example.com",
        "https://example.com/page2"
    ]


def test_crawler_ignores_unsupported_url_schemes(monkeypatch):
    """Crawler should ignore links with unsupported URL schemes."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test Page",
            "links": [
                {"url": "mailto:test@example.com"},
                {"url": "javascript:void(0)"},
                {"url": "ftp://example.com/file"},
                {"url": "https://example.com/page2"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert len(results) == 2

    assert scraped_urls == [
        "https://example.com",
        "https://example.com/page2"
    ]


def test_crawler_ignores_links_without_urls(monkeypatch):
    """Crawler should ignore links with missing or empty URLs."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test Page",
            "links": [
                {},
                {"url": ""},
                {"url": None},
                {"url": "https://example.com/page2"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert len(results) == 2

    assert scraped_urls == [
        "https://example.com",
        "https://example.com/page2"
    ]


def test_crawler_ignores_subdomains(monkeypatch):
    """Crawler should not crawl links from different subdomains."""

    scraped_urls = []

    def mock_fetch(url):
        scraped_urls.append(url)
        return "<html></html>"

    def mock_extract(html, url):
        return {
            "title": "Test Page",
            "links": [
                {"url": "https://blog.example.com/article"},
                {"url": "https://shop.example.com/product"},
                {"url": "https://example.com/page2"}
            ]
        }

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        mock_extract
    )

    monkeypatch.setattr(
        crawler_module.time,
        "sleep",
        lambda seconds: None
    )

    results = crawler_module.crawl_website(
        "https://example.com",
        max_pages=5
    )

    assert len(results) == 2

    assert scraped_urls == [
        "https://example.com",
        "https://example.com/page2"
    ]

    assert "https://blog.example.com/article" not in scraped_urls
    assert "https://shop.example.com/product" not in scraped_urls


def test_crawler_skips_unsupported_start_url(monkeypatch):
    """Crawler should skip a starting URL with an unsupported scheme."""

    fetch_called = []

    def mock_fetch(url):
        fetch_called.append(url)
        return "<html></html>"

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        mock_fetch
    )

    progress_events = []

    results = crawler_module.crawl_website(
        "ftp://example.com",
        max_pages=5,
        progress_callback=progress_events.append
    )

    assert results == []
    assert fetch_called == []

    assert any(
        event["event"] == "crawl_started"
        for event in progress_events
    )

    assert any(
        event["event"] == "crawl_completed"
        for event in progress_events
    )

def test_crawler_skips_already_visited_urls(monkeypatch):

    from collections import deque as real_deque
    import scrapers.crawler as crawler_module

    start_url = "https://example.com"

    # Add the same URL twice to the queue
    monkeypatch.setattr(
        crawler_module,
        "deque",
        lambda items: real_deque([start_url, start_url])
    )

    fetch_mock = Mock(return_value="<html></html>")

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        fetch_mock
    )

    monkeypatch.setattr(
        crawler_module,
        "extract_data",
        lambda html, url: {
            "title": "Example",
            "links": []
        }
    )

    results = crawler_module.crawl_website(start_url)

    assert len(results) == 1
    assert fetch_mock.call_count == 1

def test_crawler_skips_external_domain_in_queue(monkeypatch):

    from collections import deque as real_deque
    import scrapers.crawler as crawler_module

    start_url = "https://example.com"
    external_url = "https://google.com"

    monkeypatch.setattr(
        crawler_module,
        "deque",
        lambda items: real_deque([external_url])
    )

    fetch_mock = Mock(return_value="<html></html>")

    monkeypatch.setattr(
        crawler_module,
        "fetch_website",
        fetch_mock
    )

    results = crawler_module.crawl_website(start_url)

    assert results == []
    fetch_mock.assert_not_called()

def test_validate_url_handles_empty_dns_results(monkeypatch):

    monkeypatch.setattr(
        scraper_module.socket,
        "getaddrinfo",
        lambda *args, **kwargs: []
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="Unable to resolve the website hostname."
    ):
        scraper_module.validate_public_url(
            "https://example.com"
        )

def test_validate_url_handles_dns_resolution_error(monkeypatch):

    def raise_dns_error(*args, **kwargs):
        raise scraper_module.socket.gaierror(
            "DNS resolution failed"
        )

    monkeypatch.setattr(
        scraper_module.socket,
        "getaddrinfo",
        raise_dns_error
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="Unable to resolve the website hostname."
    ):
        scraper_module.validate_public_url(
            "https://example.com"
        )

def test_fetch_website_handles_redirect_without_location(monkeypatch):

    response = Mock()
    response.is_redirect = True
    response.headers = {}
    response.close = Mock()

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(return_value=response)
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website returned an invalid redirect."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

    assert response.close.call_count >= 1

def test_fetch_website_rejects_unsupported_3xx_response(monkeypatch):

    response = Mock()
    response.is_redirect = False
    response.status_code = 304
    response.headers = {"Content-Type": "text/html"}
    response.close = Mock()

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(return_value=response)
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website returned an unsupported redirect."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_fetch_website_skips_empty_download_chunks(monkeypatch):

    response = Mock()
    response.is_redirect = False
    response.status_code = 200
    response.headers = {
        "Content-Type": "text/html"
    }
    response.encoding = "utf-8"

    response.iter_content.return_value = [
        b"<html>",
        b"",
        b"<body>Hello</body>",
        b"",
        b"</html>"
    ]

    response.close = Mock()

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(return_value=response)
    )

    result = scraper_module.fetch_website(
        "https://example.com"
    )

    assert result == "<html><body>Hello</body></html>"

def test_fetch_website_handles_download_timeout(monkeypatch):

    response = Mock()
    response.is_redirect = False
    response.status_code = 200
    response.headers = {
        "Content-Type": "text/html"
    }
    response.encoding = "utf-8"
    response.iter_content.return_value = [b"<html>Slow page</html>"]

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(return_value=response)
    )

    monkeypatch.setattr(
        scraper_module.time,
        "monotonic",
        Mock(side_effect=[
            0,
            scraper_module.MAX_DOWNLOAD_TIME + 1
        ])
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The webpage took too long to download."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_fetch_website_handles_connection_error(monkeypatch):

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(
            side_effect=requests.exceptions.ConnectionError(
                "Connection failed"
            )
        )
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="Unable to connect to the website."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_fetch_website_handles_unexpected_request_error(monkeypatch):

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(
            side_effect=requests.exceptions.RequestException(
                "Unexpected request failure"
            )
        )
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="An unexpected error occurred while fetching the website."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_fetch_website_handles_http_error_without_response(monkeypatch):

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    http_error = requests.exceptions.HTTPError(
        "HTTP request failed"
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(side_effect=http_error)
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website returned HTTP error None."
    ) as error_info:

        scraper_module.fetch_website(
            "https://example.com"
        )

    assert error_info.value.status_code is None

def test_fetch_website_rejects_oversized_response(monkeypatch):

    response = Mock()
    response.is_redirect = False
    response.status_code = 200
    response.headers = {
        "Content-Type": "text/html"
    }
    response.encoding = "utf-8"

    response.iter_content.return_value = [
        b"A" * (scraper_module.MAX_RESPONSE_SIZE + 1)
    ]

    response.close = Mock()

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(return_value=response)
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The webpage is too large."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_validate_url_rejects_missing_hostname():

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="Invalid website hostname."
    ):
        scraper_module.validate_public_url("https://")

def test_fetch_website_handles_request_timeout(monkeypatch):

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(
            side_effect=requests.exceptions.Timeout(
                "Request timed out"
            )
        )
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website took too long to respond."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

def test_fetch_website_handles_http_403_error(monkeypatch):

    response = Mock()
    response.status_code = 403

    http_error = requests.exceptions.HTTPError(
        "403 Forbidden",
        response=response
    )

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        Mock(side_effect=http_error)
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website returned HTTP error 403."
    ) as error_info:

        scraper_module.fetch_website(
            "https://example.com"
        )

    assert error_info.value.status_code == 403

def test_fetch_website_rejects_too_many_redirects(monkeypatch):

    responses = []

    for _ in range(scraper_module.MAX_REDIRECTS + 1):
        response = Mock()
        response.is_redirect = True
        response.headers = {"Location": "/next"}
        response.close = Mock()
        responses.append(response)

    monkeypatch.setattr(
        scraper_module,
        "validate_public_url",
        lambda url: None
    )

    request_mock = Mock(side_effect=responses)

    monkeypatch.setattr(
        scraper_module.requests,
        "get",
        request_mock
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website redirected too many times."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )

    assert request_mock.call_count == (
        scraper_module.MAX_REDIRECTS + 1
    )

def test_validate_url_handles_invalid_port():

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website URL is invalid."
    ):
        scraper_module.validate_public_url(
            "https://example.com:abc"
        )

def test_fetch_website_handles_empty_redirect_loop(monkeypatch):

    # Simulate a redirect loop with zero iterations
    monkeypatch.setattr(
        scraper_module,
        "MAX_REDIRECTS",
        -1
    )

    with pytest.raises(
        scraper_module.WebsiteFetchError,
        match="The website redirected too many times."
    ):
        scraper_module.fetch_website(
            "https://example.com"
        )