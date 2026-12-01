# Universal Web Scraper v1.0

**Live Demo:** https://universal-web-scraper-wo7c.onrender.com

A web-based tool to extract website content, links, headings, images, tables and SEO metadata, with CSV, JSON and Excel exports.

A Python-based web scraping application that extracts website content, crawls multiple pages, displays structured results, and exports collected data into CSV, JSON, and Excel formats.

## Features

- Single-page website scraping
- Multi-page website crawling
- Same-hostname crawling restrictions
- Live crawling progress updates
- Website title and heading extraction
- Paragraph and hyperlink extraction
- HTML table extraction
- Image URL extraction
- SEO metadata extraction
- CSV, JSON, and Excel exports
- Scraping history with search, view, and delete functionality
- URL validation and redirect handling
- Response-size and download-time limits
- Automated tests using pytest

## Screenshots

### Main Dashboard
![Main Dashboard](dashboard.webp)

### Scraping Results
![Scraping Results](results.webp)

### Scraping History
![Scraping History](history.webp)

## Technology Stack

### Backend
- Python
- Flask
- Requests
- BeautifulSoup4

### Data Processing and Export
- Pandas
- OpenPyXL
- lxml

### Frontend
- HTML
- CSS
- JavaScript

### Testing
- Pytest
- Pytest-Cov

## Project Structure

```text
Universal-Web-Scraper/
│
├── backend/
│   ├── __init__.py
│   ├── app.py
│   ├── database.py
│   └── routes.py
│
├── scrapers/
│   ├── __init__.py
│   ├── scraper.py
│   ├── extractor.py
│   └── crawler.py
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── tests/
│   ├── __init__.py
│   ├── test_api.py
│   ├── test_database.py
│   └── test_scraper.py
│
├── database/
├── exports/
├── run.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Installation

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd universal-web-scraper
```

Replace `YOUR_REPOSITORY_URL` with your actual Git repository URL.

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Install testing dependencies

```bash
pip install pytest pytest-cov
```

## Running the Application

From the project root, execute:

```bash
python run.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000
```

Enter a website URL and start scraping.

## Running Automated Tests

Run all tests:

```bash
pytest
```

Run tests with code coverage:

```bash
pytest --cov=backend --cov=scrapers --cov-report=term-missing
```

## Export Formats

The application supports:

- CSV (.csv)
- JSON (.json)
- Excel (.xlsx)

## Security Considerations

The application implements several protective measures:

- HTTP and HTTPS protocol restrictions
- Private and non-public IP address validation
- Localhost restrictions
- URL credential restrictions
- Standard HTTP/HTTPS port restrictions
- Manual redirect validation
- Same-hostname restrictions during crawling
- Maximum redirect count
- Maximum response size
- Download timeout controls

**Important:** DNS validation and HTTP connection resolution are separate operations. DNS rebinding and other connection-level SSRF risks may remain. Additional network-level protections and connection-level IP enforcement are required before exposing this application to untrusted users in production.

Only scrape websites you are authorized to access. Respect website terms, robots policies, and applicable laws.

## Testing Status

At the current development checkpoint:

- 109 automated tests passed
- 97% total code coverage
- Python compilation check passed
- Dependency consistency check passed
- Flask frontend smoke tests returned HTTP 200

These results describe the tested development version and do not guarantee the absence of defects.

## Version

**Universal Web Scraper v1.0**

