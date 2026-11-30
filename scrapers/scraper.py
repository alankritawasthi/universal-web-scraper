
import time
import requests
import logging
import socket
import ipaddress

from urllib.parse import urlparse, urljoin


# ==========================================
# CONFIGURATION
# ==========================================

logger = logging.getLogger(__name__)

MAX_REDIRECTS = 5
MAX_RESPONSE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_DOWNLOAD_TIME = 30  # 30 seconds


# ==========================================
# CUSTOM EXCEPTION
# ==========================================

class WebsiteFetchError(Exception):
    """
    Custom exception for website fetching failures.
    """

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


# ==========================================
# PUBLIC URL VALIDATION
# ==========================================

def validate_public_url(url):
    """
    Validate that a URL points to a publicly accessible IP address.

    Blocks:
    - Localhost
    - Private IP addresses
    - Restricted IP addresses
    - Non-HTTP/HTTPS protocols
    - Non-standard ports
    - URLs containing login credentials
    """

    try:
        parsed = urlparse(url)

        # Allow only HTTP and HTTPS
        if parsed.scheme not in ("http", "https"):
            raise WebsiteFetchError(
                "Only HTTP and HTTPS URLs are supported."
            )

        hostname = parsed.hostname

        if not hostname:
            raise WebsiteFetchError(
                "Invalid website hostname."
            )

        # Block embedded username and password
        if parsed.username is not None or parsed.password is not None:
            raise WebsiteFetchError(
                "URLs containing login credentials are not allowed."
            )

        # Allow only standard web ports
        allowed_ports = {
            "http": 80,
            "https": 443
        }

        port = parsed.port or allowed_ports[parsed.scheme]

        if port != allowed_ports[parsed.scheme]:
            raise WebsiteFetchError(
                "Only standard HTTP and HTTPS ports are allowed."
            )

        # Block localhost
        if (
            hostname.lower() == "localhost"
            or hostname.lower().endswith(".localhost")
        ):
            raise WebsiteFetchError(
                "Access to localhost is not allowed."
            )

        # Resolve hostname to IP addresses
        try:
            addresses = socket.getaddrinfo(
                hostname,
                port,
                type=socket.SOCK_STREAM
            )

        except socket.gaierror as error:
            raise WebsiteFetchError(
                "Unable to resolve the website hostname."
            ) from error

        if not addresses:
            raise WebsiteFetchError(
                "Unable to resolve the website hostname."
            )

        # Block private and non-public IP addresses
        for address in addresses:

            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                raise WebsiteFetchError(
                    "Access to private or restricted IP addresses "
                    "is not allowed."
                )

        return True

    except WebsiteFetchError:
        raise

    except (ValueError, TypeError) as error:
        raise WebsiteFetchError(
            "The website URL is invalid."
        ) from error


# ==========================================
# WEBSITE FETCHING
# ==========================================

def fetch_website(
    url,
    return_final_url=False,
    allowed_hostname=None
):
    """
    Fetch HTML from a publicly accessible website.

    Validates URLs, redirects, response type,
    response size and download duration.

    Args:
        url (str): Website URL.
        return_final_url (bool): Return HTML and final URL
            when True.
        allowed_hostname (str, optional): Restrict redirects
            to this exact hostname.

    Returns:
        str: Website HTML content.

        tuple: (HTML content, final URL) when
            return_final_url=True.

    Raises:
        WebsiteFetchError: If the website cannot be fetched.
    """

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; UniversalWebScraper/1.0)"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,"
            "application/xml;q=0.9,*/*;q=0.8"
        )
    }

    current_url = url
    response = None

    try:

        # Handle redirects manually
        for redirect_count in range(MAX_REDIRECTS + 1):

            # Check allowed hostname before making a request
            if allowed_hostname is not None:

                current_hostname = urlparse(
                    current_url
                ).hostname

                if (
                    not current_hostname
                    or current_hostname.lower().rstrip(".")
                    != allowed_hostname.lower().rstrip(".")
                ):
                    raise WebsiteFetchError(
                        "External domain redirects are not allowed."
                    )

            # Validate every destination before requesting it
            validate_public_url(current_url)

            response = requests.get(
                current_url,
                headers=headers,
                timeout=(5, 20),
                allow_redirects=False,
                stream=True
            )

            # Handle redirects
            if response.is_redirect:

                location = response.headers.get("Location")

                response.close()
                response = None

                if not location:
                    raise WebsiteFetchError(
                        "The website returned an invalid redirect."
                    )

                if redirect_count >= MAX_REDIRECTS:
                    raise WebsiteFetchError(
                        "The website redirected too many times."
                    )

                current_url = urljoin(
                    current_url,
                    location
                )

                continue

            # Reject other unsupported 3xx responses
            if 300 <= response.status_code < 400:
                raise WebsiteFetchError(
                    "The website returned an unsupported redirect."
                )

            # Detect HTTP errors such as 403, 404 and 500
            response.raise_for_status()

            # Check whether the response contains HTML
            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            if not (
                "text/html" in content_type
                or "application/xhtml+xml" in content_type
            ):
                raise WebsiteFetchError(
                    "This website did not return an HTML page."
                )

            # Download the response in small chunks
            downloaded_data = bytearray()

            download_start_time = time.monotonic()

            for chunk in response.iter_content(
                chunk_size=64 * 1024
            ):

                # Check total download time
                if (
                    time.monotonic() - download_start_time
                    > MAX_DOWNLOAD_TIME
                ):
                    raise WebsiteFetchError(
                        "The webpage took too long to download."
                    )

                if not chunk:
                    continue

                downloaded_data.extend(chunk)

                # Check maximum response size
                if len(downloaded_data) > MAX_RESPONSE_SIZE:
                    raise WebsiteFetchError(
                        "The webpage is too large. "
                        "Maximum allowed size is 5 MB."
                    )

            # Decode downloaded HTML
            encoding = response.encoding or "utf-8"

            html_content = downloaded_data.decode(
                encoding,
                errors="replace"
            )

            logger.info(
                "Successfully fetched website: %s",
                current_url
            )

            # Return immediately after successful download
            if return_final_url:
                return html_content, current_url

            return html_content

        # If the redirect loop finishes without a successful page
        raise WebsiteFetchError(
            "The website redirected too many times."
        )

    except WebsiteFetchError:
        raise

    except requests.exceptions.Timeout as error:

        logger.warning(
            "Website request timed out: %s",
            current_url
        )

        raise WebsiteFetchError(
            "The website took too long to respond. Please try again."
        ) from error

    except requests.exceptions.HTTPError as error:

        status_code = (
            error.response.status_code
            if error.response is not None
            else None
        )

        logger.warning(
            "HTTP error while fetching %s: %s",
            current_url,
            status_code
        )

        raise WebsiteFetchError(
            f"The website returned HTTP error {status_code}.",
            status_code=status_code
        ) from error

    except requests.exceptions.ConnectionError as error:

        logger.warning(
            "Connection failed: %s",
            current_url
        )

        raise WebsiteFetchError(
            "Unable to connect to the website. "
            "Please check your internet connection or the website URL."
        ) from error

    except requests.exceptions.RequestException as error:

        logger.exception(
            "Unexpected request error: %s",
            current_url
        )

        raise WebsiteFetchError(
            "An unexpected error occurred while fetching the website."
        ) from error

    finally:

        # Always close the response
        if response is not None:
            response.close()
