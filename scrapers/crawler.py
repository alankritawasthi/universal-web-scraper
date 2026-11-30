
import inspect
import time

from collections import deque
from urllib.parse import urlparse, urldefrag

from scrapers.scraper import fetch_website
from scrapers.extractor import extract_data


def _fetch_page(url, domain):
    """
    Fetch a page while supporting both the real scraper
    and simple one-argument test mock functions.

    The real fetch_website function receives redirect
    validation arguments. Simple test mocks receive only
    the URL.
    """

    try:
        parameters = inspect.signature(fetch_website).parameters

        accepts_kwargs = any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        )

        supports_redirect_options = (
            accepts_kwargs
            or {
                "return_final_url",
                "allowed_hostname"
            }.issubset(parameters)
        )

    except (TypeError, ValueError):
        supports_redirect_options = True

    if supports_redirect_options:
        return fetch_website(
            url,
            return_final_url=True,
            allowed_hostname=domain
        )

    return fetch_website(url)


def crawl_website(start_url, max_pages=5, progress_callback=None):
    """
    Crawl multiple pages within the same website.

    Args:
        start_url (str): Starting website URL.
        max_pages (int): Maximum number of successfully scraped pages.
        progress_callback (callable, optional):
            Function that receives progress event dictionaries.

    Returns:
        list: Successfully scraped pages and their extracted data.
    """

    visited = set()
    queue = deque([start_url])
    results = []

    # Identify the starting website hostname.
    domain = urlparse(start_url).hostname

    if not domain:
        return results

    domain = domain.lower().rstrip(".")

    pages_processed = 0

    def report_progress(event, **details):
        """
        Send progress information to the backend.
        Progress reporting must not interrupt the crawler.
        """

        if progress_callback:
            try:
                progress_callback({
                    "event": event,
                    "pages_scraped": len(results),
                    "pages_processed": pages_processed,
                    "max_pages": max_pages,
                    "total_queued": len(queue),
                    **details
                })

            except Exception as error:
                print("Progress reporting error:", error)

    # Notify that crawling has started.
    report_progress(
        "crawl_started",
        start_url=start_url
    )

    while queue and len(results) < max_pages:

        current_url = queue.popleft()

        # Remove URL fragments.
        current_url = urldefrag(current_url)[0]

        if current_url in visited:
            continue

        parsed_url = urlparse(current_url)

        # Allow only HTTP and HTTPS.
        if parsed_url.scheme not in ("http", "https"):
            continue

        # Stay within the starting hostname.
        current_hostname = (
            parsed_url.hostname.lower().rstrip(".")
            if parsed_url.hostname
            else None
        )

        if current_hostname != domain:
            continue

        visited.add(current_url)
        pages_processed += 1

        print(f"Scraping: {current_url}")

        report_progress(
            "page_started",
            current_url=current_url,
            page_number=pages_processed
        )

        try:
            # Fetch the page and validate redirect destinations.
            fetched = _fetch_page(current_url, domain)

            # Support both tuple and string responses.
            if isinstance(fetched, tuple):
                html, final_url = fetched
            else:
                html = fetched
                final_url = current_url

            # Verify the final hostname.
            final_hostname = urlparse(final_url).hostname

            if (
                not final_hostname
                or final_hostname.lower().rstrip(".") != domain
            ):
                raise ValueError(
                    "External domain redirects are not allowed."
                )

            # Handle empty HTML.
            if not html:
                report_progress(
                    "page_failed",
                    current_url=current_url,
                    page_number=pages_processed,
                    error="Unable to fetch website content."
                )
                continue

            # Extract website information.
            data = extract_data(html, current_url)

            # Save successfully scraped page.
            page_result = {
                "url": current_url,
                "data": data
            }

            results.append(page_result)

            report_progress(
                "page_completed",
                current_url=current_url,
                page_number=pages_processed,
                title=data.get("title", "Untitled Page")
            )

            # Discover new internal links.
            for link in data.get("links", []):

                if not isinstance(link, dict):
                    continue

                next_url = link.get("url")

                if not next_url or not isinstance(next_url, str):
                    continue

                # Remove URL fragments.
                next_url = urldefrag(next_url)[0]

                parsed_next = urlparse(next_url)

                next_hostname = (
                    parsed_next.hostname.lower().rstrip(".")
                    if parsed_next.hostname
                    else None
                )

                if (
                    parsed_next.scheme in ("http", "https")
                    and next_hostname == domain
                    and next_url not in visited
                    and next_url not in queue
                ):
                    queue.append(next_url)

        except Exception as error:

            print(f"Error scraping {current_url}: {error}")

            report_progress(
                "page_failed",
                current_url=current_url,
                page_number=pages_processed,
                error=str(error)
            )

        # Be respectful to the website.
        if queue and len(results) < max_pages:
            time.sleep(1)

    print(f"Total pages scraped: {len(results)}")

    report_progress(
        "crawl_completed",
        total_pages=len(results),
        total_processed=pages_processed,
        results=results
    )

    return results
