
from scrapers.crawler import crawl_website


def test_crawler_demo():

    # Demo website for practicing web scraping
    url = "https://books.toscrape.com/"

    # Crawl maximum 3 pages
    results = crawl_website(url, max_pages=3)

    assert isinstance(results, list)
    assert len(results) <= 3

    for page in results:
        assert "url" in page
        assert "data" in page

        print("Scraped:", page["url"])


if __name__ == "__main__":
    test_crawler_demo()
