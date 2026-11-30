
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import re


def clean_text(text):
    """Remove unnecessary whitespace from text."""

    return re.sub(r"\s+", " ", text).strip()


def extract_data(html, base_url=""):
    """Extract structured information from website HTML."""

    soup = BeautifulSoup(html, "html.parser")

    # Remove unnecessary elements
    for element in soup([
        "script", "style", "noscript"
    ]):
        element.decompose()

    data = {
        "title": "",
        "headings": [],
        "headings_by_level": {
            "h1": [],
            "h2": [],
            "h3": []
        },
        "links": [],
        "paragraphs": [],
        "tables": [],
        "images": [],
        "metadata": {
            "description": "",
            "keywords": ""
        }
    }

    # 1. Extract title
    if soup.title:
        data["title"] = clean_text(
            soup.title.get_text(" ", strip=True)
        )

    # 2. Extract organized headings
    for level in ["h1", "h2", "h3"]:

        for heading in soup.find_all(level):

            text = clean_text(
                heading.get_text(" ", strip=True)
            )

            if text:
                data["headings"].append(text)
                data["headings_by_level"][level].append(text)

    # 3. Extract links
    for link in soup.find_all("a", href=True):

        href = link.get("href", "").strip()

        if not href or href.startswith(
            ("javascript:", "mailto:", "tel:")
        ):
            continue

        data["links"].append({
            "text": clean_text(
                link.get_text(" ", strip=True)
            ),
            "url": urljoin(base_url, href)
        })

    # 4. Extract paragraphs
    for paragraph in soup.find_all("p"):

        text = clean_text(
            paragraph.get_text(" ", strip=True)
        )

        if text:
            data["paragraphs"].append(text)

    # 5. Extract HTML tables
    for table in soup.find_all("table"):

        rows = []

        for tr in table.find_all("tr"):

            cells = [
                clean_text(cell.get_text(" ", strip=True))
                for cell in tr.find_all(["th", "td"])
            ]

            if cells:
                rows.append(cells)

        if rows:

            headers = rows[0]
            table_rows = rows[1:]

            data["tables"].append({
                "headers": headers,
                "rows": table_rows
            })

    # 6. Extract images
    for img in soup.find_all("img"):

        image_url = (
            img.get("src")
            or img.get("data-src")
            or img.get("data-lazy-src")
        )

        if image_url:

            data["images"].append({
                "url": urljoin(base_url, image_url),
                "alt": clean_text(img.get("alt", ""))
            })

    # 7. Extract SEO metadata
    description = soup.find(
        "meta", attrs={"name": "description"}
    )

    keywords = soup.find(
        "meta", attrs={"name": "keywords"}
    )

    if description:
        data["metadata"]["description"] = clean_text(
            description.get("content", "")
        )

    if keywords:
        data["metadata"]["keywords"] = clean_text(
            keywords.get("content", "")
        )

    return data
