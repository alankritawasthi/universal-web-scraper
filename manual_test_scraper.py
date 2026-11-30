
from scrapers.scraper import fetch_website
from scrapers.extractor import extract_data

url = "https://example.com"

print("Starting scraper...")

html = fetch_website(url)

if html:
    result = extract_data(html)

    print("\nWebsite Title:")
    print(result["title"])

    print("\nHeadings:")
    print(result["headings"])

    print("\nLinks:")
    print(result["links"])

    print("\nParagraphs:")
    print(result["paragraphs"])

else:
    print("Could not scrape website.")
