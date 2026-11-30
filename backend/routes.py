
# ==========================================
# UNIVERSAL WEB SCRAPER - BACKEND ROUTES
# ==========================================

import io
import csv
import json

import pandas as pd

from openpyxl import Workbook

from flask import (
    Blueprint,
    request,
    jsonify,
    send_file,
    Response,
    stream_with_context
)

import queue
import threading

from urllib.parse import urlparse

from backend.database import (
    save_scrape,
    get_all_history,
    get_history_by_id,
    delete_history
)

from scrapers.scraper import fetch_website, WebsiteFetchError
from scrapers.extractor import extract_data
from scrapers.crawler import crawl_website


api = Blueprint("api", __name__)


# ==========================================
# HELPER: VALIDATE WEBSITE URL
# ==========================================

def is_valid_url(url):

    parsed_url = urlparse(url)

    return (
        parsed_url.scheme in ["http", "https"]
        and bool(parsed_url.hostname)
    )


# ==========================================
# 1. SINGLE-PAGE SCRAPING API
# ==========================================


@api.route("/api/scrape", methods=["POST"])
def scrape_website():

    data = request.get_json(silent=True) or {}

    url = data.get("url", "").strip()

    # Validate URL
    if not is_valid_url(url):
        return jsonify({
            "success": False,
            "error": "Please enter a valid HTTP or HTTPS URL.",
            "error_type": "invalid_url"
        }), 400

    try:

        # Fetch website HTML
        html = fetch_website(url)

        # Extract website information
        result = extract_data(html, url)

        # Save successful scraping result
        record_id = save_scrape(url, result)

        return jsonify({
            "success": True,
            "id": record_id,
            "url": url,
            "data": result
        })

    except WebsiteFetchError as error:

        logger_message = str(error)

        print("Website fetching error:", logger_message)

        return jsonify({
            "success": False,
            "error": logger_message,
            "error_type": "website_fetch_error",
            "upstream_status": error.status_code
        }), 502

    except Exception as error:

        print("Unexpected scraping error:", error)

        return jsonify({
            "success": False,
            "error": "An unexpected error occurred while scraping the website.",
            "error_type": "internal_error"
        }), 500
 


# ==========================================
# 2. SINGLE-PAGE EXPORT API
# CSV / JSON / EXCEL
# ==========================================

@api.route("/api/export", methods=["POST"])
def export_data():

    payload = request.get_json(silent=True) or {}

    export_format = payload.get("format", "").lower()

    data = payload.get("data", {})

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid export data"
        }), 400

    if export_format not in ["csv", "json", "xlsx"]:
        return jsonify({
            "error": "Unsupported export format"
        }), 400

    output = io.BytesIO()

    try:

        # JSON EXPORT
        if export_format == "json":

            output.write(
                json.dumps(
                    data,
                    indent=4,
                    ensure_ascii=False
                ).encode("utf-8")
            )

            mimetype = "application/json"
            filename = "scraped_data.json"

        # CSV EXPORT
        elif export_format == "csv":

            rows = []

            rows.append({
                "Type": "Title",
                "Text": data.get("title", ""),
                "URL": ""
            })

            for heading in data.get("headings", []):

                rows.append({
                    "Type": "Heading",
                    "Text": heading,
                    "URL": ""
                })

            for link in data.get("links", []):

                rows.append({
                    "Type": "Link",
                    "Text": link.get("text", ""),
                    "URL": link.get("url", "")
                })

            for paragraph in data.get("paragraphs", []):

                rows.append({
                    "Type": "Paragraph",
                    "Text": paragraph,
                    "URL": ""
                })

            text_output = io.StringIO()

            writer = csv.DictWriter(
                text_output,
                fieldnames=["Type", "Text", "URL"]
            )

            writer.writeheader()
            writer.writerows(rows)

            output.write(
                ("\ufeff" + text_output.getvalue()).encode("utf-8")
            )

            mimetype = "text/csv"
            filename = "scraped_data.csv"

        # EXCEL EXPORT
        else:

            with pd.ExcelWriter(
                output,
                engine="openpyxl"
            ) as writer:

                pd.DataFrame([{
                    "Website Title": data.get("title", "")
                }]).to_excel(
                    writer,
                    sheet_name="Summary",
                    index=False
                )

                pd.DataFrame({
                    "Heading": data.get("headings", [])
                }).to_excel(
                    writer,
                    sheet_name="Headings",
                    index=False
                )

                pd.DataFrame(
                    data.get("links", []),
                    columns=["text", "url"]
                ).to_excel(
                    writer,
                    sheet_name="Links",
                    index=False
                )

                pd.DataFrame({
                    "Paragraph": data.get("paragraphs", [])
                }).to_excel(
                    writer,
                    sheet_name="Paragraphs",
                    index=False
                )

            mimetype = (
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            )

            filename = "scraped_data.xlsx"

        output.seek(0)

        return send_file(
            output,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename
        )

    except Exception as error:

        return jsonify({
            "error": str(error)
        }), 500


# ==========================================
# 3. MULTI-PAGE SCRAPING API
# ==========================================

@api.route("/api/crawl", methods=["POST"])
def crawl_website_api():

    payload = request.get_json(silent=True) or {}

    url = payload.get("url", "").strip()

    max_pages = payload.get("max_pages", 5)

    if not is_valid_url(url):

        return jsonify({
            "success": False,
            "error": "Please enter a valid HTTP or HTTPS URL."
        }), 400

    try:

        max_pages = int(max_pages)

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Maximum pages must be a number."
        }), 400

    if max_pages < 1 or max_pages > 20:

        return jsonify({
            "success": False,
            "error": "Maximum pages must be between 1 and 20."
        }), 400

    try:

        results = crawl_website(
            url,
            max_pages=max_pages
        )

        return jsonify({
            "success": True,
            "total_pages": len(results),
            "results": results
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


# ==========================================
# 3A. LIVE MULTI-PAGE CRAWLING API
# SERVER-SENT EVENTS (SSE)
# ==========================================

@api.route("/api/crawl/stream", methods=["POST"])
def crawl_website_stream():

    payload = request.get_json(silent=True) or {}

    url = payload.get("url", "").strip()
    max_pages = payload.get("max_pages", 5)

    # Validate URL
    if not is_valid_url(url):

        return jsonify({
            "success": False,
            "error": "Please enter a valid HTTP or HTTPS URL."
        }), 400

    # Validate maximum pages
    try:
        max_pages = int(max_pages)

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Maximum pages must be a number."
        }), 400

    if max_pages < 1 or max_pages > 20:

        return jsonify({
            "success": False,
            "error": "Maximum pages must be between 1 and 20."
        }), 400

    # Queue transfers progress from crawler thread
    # to the streaming response.
    event_queue = queue.Queue()

    def run_crawler():

        try:

            def progress_callback(progress_data):
                event_queue.put(progress_data)

            # Run crawler with live progress reporting
            crawl_website(
                url,
                max_pages=max_pages,
                progress_callback=progress_callback
            )

        except Exception as error:

            event_queue.put({
                "event": "crawl_error",
                "error": str(error)
            })

        finally:

            # Signal that the background task has ended
            event_queue.put(None)

    def generate_events():

        # Start crawler in a background thread
        crawler_thread = threading.Thread(
            target=run_crawler,
            daemon=True
        )

        crawler_thread.start()

        while True:

            try:
                event_data = event_queue.get(timeout=15)

            except queue.Empty:

                # Keep the connection alive
                yield ": keep-alive\n\n"
                continue

            if event_data is None:
                break

            # Convert progress event into SSE format
            message = json.dumps(
                event_data,
                ensure_ascii=False
            )

            yield f"data: {message}\n\n"

    return Response(
        stream_with_context(generate_events()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

# ==========================================
# 4. MULTI-PAGE EXPORT API
# CSV / JSON / EXCEL
# ==========================================

@api.route("/api/export/crawl", methods=["POST"])
def export_crawl_data():

    payload = request.get_json(silent=True) or {}

    export_format = payload.get("format", "").lower()

    pages = payload.get("pages", [])

    if not isinstance(pages, list) or not pages:

        return jsonify({
            "success": False,
            "error": "No multi-page scraping data provided."
        }), 400

    if export_format not in ["csv", "json", "xlsx"]:

        return jsonify({
            "success": False,
            "error": "Unsupported export format."
        }), 400

    output = io.BytesIO()

    try:

        # ----------------------------------
        # JSON EXPORT
        # ----------------------------------

        if export_format == "json":

            output.write(
                json.dumps(
                    pages,
                    indent=4,
                    ensure_ascii=False
                ).encode("utf-8")
            )

            mimetype = "application/json"

            filename = "multi_page_scraped_data.json"

        # ----------------------------------
        # CSV EXPORT
        # ----------------------------------

        elif export_format == "csv":

            rows = []

            for index, page in enumerate(pages, start=1):

                page_data = page.get("data", {})

                page_url = page.get("url", "")

                rows.append({
                    "Page": index,
                    "URL": page_url,
                    "Type": "Title",
                    "Text": page_data.get("title", ""),
                    "Link URL": ""
                })

                for heading in page_data.get("headings", []):

                    rows.append({
                        "Page": index,
                        "URL": page_url,
                        "Type": "Heading",
                        "Text": heading,
                        "Link URL": ""
                    })

                for paragraph in page_data.get("paragraphs", []):

                    rows.append({
                        "Page": index,
                        "URL": page_url,
                        "Type": "Paragraph",
                        "Text": paragraph,
                        "Link URL": ""
                    })

                for link in page_data.get("links", []):

                    rows.append({
                        "Page": index,
                        "URL": page_url,
                        "Type": "Link",
                        "Text": link.get("text", ""),
                        "Link URL": link.get("url", "")
                    })

            text_output = io.StringIO()

            writer = csv.DictWriter(
                text_output,
                fieldnames=[
                    "Page",
                    "URL",
                    "Type",
                    "Text",
                    "Link URL"
                ]
            )

            writer.writeheader()

            writer.writerows(rows)

            output.write(
                ("\ufeff" + text_output.getvalue()).encode("utf-8")
            )

            mimetype = "text/csv"

            filename = "multi_page_scraped_data.csv"

        # ----------------------------------
        # EXCEL EXPORT
        # ----------------------------------

        else:

            with pd.ExcelWriter(
                output,
                engine="openpyxl"
            ) as writer:

                summary = []
                headings = []
                paragraphs = []
                links = []
                images = []
                tables = []

                for index, page in enumerate(pages, start=1):

                    page_data = page.get("data", {})

                    page_url = page.get("url", "")

                    # Summary
                    summary.append({
                        "Page": index,
                        "URL": page_url,
                        "Title": page_data.get("title", "")
                    })

                    # Headings
                    for heading in page_data.get("headings", []):

                        headings.append({
                            "Page": index,
                            "URL": page_url,
                            "Heading": heading
                        })

                    # Paragraphs
                    for paragraph in page_data.get("paragraphs", []):

                        paragraphs.append({
                            "Page": index,
                            "URL": page_url,
                            "Paragraph": paragraph
                        })

                    # Links
                    for link in page_data.get("links", []):

                        links.append({
                            "Page": index,
                            "Text": link.get("text", ""),
                            "URL": link.get("url", "")
                        })

                    # Images
                    for image in page_data.get("images", []):

                        images.append({
                            "Page": index,
                            "Image URL": image.get("url", ""),
                            "Alt Text": image.get("alt", "")
                        })

                    # Tables
                    for table_index, table in enumerate(
                        page_data.get("tables", []),
                        start=1
                    ):

                        tables.append({
                            "Page": index,
                            "Table": table_index,
                            "Headers": json.dumps(
                                table.get("headers", []),
                                ensure_ascii=False
                            ),
                            "Rows": json.dumps(
                                table.get("rows", []),
                                ensure_ascii=False
                            )
                        })

                sheets = [

                    (
                        "Summary",
                        summary,
                        ["Page", "URL", "Title"]
                    ),

                    (
                        "Headings",
                        headings,
                        ["Page", "URL", "Heading"]
                    ),

                    (
                        "Paragraphs",
                        paragraphs,
                        ["Page", "URL", "Paragraph"]
                    ),

                    (
                        "Links",
                        links,
                        ["Page", "Text", "URL"]
                    ),

                    (
                        "Images",
                        images,
                        ["Page", "Image URL", "Alt Text"]
                    ),

                    (
                        "Tables",
                        tables,
                        ["Page", "Table", "Headers", "Rows"]
                    )

                ]

                for sheet_name, records, columns in sheets:

                    pd.DataFrame(
                        records,
                        columns=columns
                    ).to_excel(
                        writer,
                        sheet_name=sheet_name,
                        index=False
                    )

            mimetype = (
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            )

            filename = "multi_page_scraped_data.xlsx"

        output.seek(0)

        return send_file(
            output,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename
        )

    except Exception as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


# ==========================================
# 5. GET ALL SCRAPING HISTORY
# ==========================================

@api.route("/api/history", methods=["GET"])
def scraping_history():

    history = get_all_history()

    return jsonify({
        "success": True,
        "history": history
    })


# ==========================================
# 6. GET HISTORY DETAILS BY ID
# ==========================================

@api.route("/api/history/<int:record_id>", methods=["GET"])
def history_details(record_id):

    record = get_history_by_id(record_id)

    if record is None:

        return jsonify({
            "success": False,
            "error": "History record not found."
        }), 404

    return jsonify({
        "success": True,
        "record": record
    })


# ==========================================
# 7. DELETE HISTORY RECORD
# ==========================================

@api.route("/api/history/<int:record_id>", methods=["DELETE"])
def delete_history_record(record_id):

    deleted = delete_history(record_id)

    if not deleted:

        return jsonify({
            "success": False,
            "error": "History record not found."
        }), 404

    return jsonify({
        "success": True,
        "message": "History record deleted successfully."
    })


# ==========================================
# 8. SINGLE-PAGE EXCEL EXPORT
# COMPLETE DATA
# ==========================================

@api.route("/api/export/excel", methods=["POST"])
def export_excel():

    payload = request.get_json(silent=True) or {}

    data = payload.get("data", payload)

    if not isinstance(data, dict) or not data:

        return jsonify({
            "success": False,
            "error": "No scraped data provided."
        }), 400

    try:

        workbook = Workbook()

        # Summary
        sheet = workbook.active
        sheet.title = "Summary"

        sheet.append(["Field", "Value"])

        sheet.append([
            "Website Title",
            data.get("title", "")
        ])

        sheet.append([
            "Website URL",
            payload.get("url", data.get("url", ""))
        ])

        # Headings
        sheet = workbook.create_sheet("Headings")

        sheet.append(["Heading"])

        for heading in data.get("headings", []):

            sheet.append([heading])

        # Links
        sheet = workbook.create_sheet("Links")

        sheet.append(["Link Text", "URL"])

        for link in data.get("links", []):

            sheet.append([
                link.get("text", ""),
                link.get("url", "")
            ])

        # Paragraphs
        sheet = workbook.create_sheet("Paragraphs")

        sheet.append(["Paragraph"])

        for paragraph in data.get("paragraphs", []):

            sheet.append([paragraph])

        # Tables
        sheet = workbook.create_sheet("Tables")

        sheet.append(["Table Number", "Row Data"])

        for index, table in enumerate(
            data.get("tables", []),
            start=1
        ):

            sheet.append([
                f"Table {index}",
                "Headers"
            ])

            for header in table.get("headers", []):

                sheet.append([
                    f"Table {index}",
                    header
                ])

            for row in table.get("rows", []):

                sheet.append([
                    f"Table {index}",
                    " | ".join(str(cell) for cell in row)
                ])

        # Images
        sheet = workbook.create_sheet("Images")

        sheet.append(["Image URL", "Alternative Text"])

        for image in data.get("images", []):

            sheet.append([
                image.get("url", ""),
                image.get("alt", "")
            ])

        # SEO Metadata
        sheet = workbook.create_sheet("SEO Metadata")

        sheet.append(["Field", "Value"])

        metadata = data.get("metadata", {})

        sheet.append([
            "Description",
            metadata.get("description", "")
        ])

        sheet.append([
            "Keywords",
            metadata.get("keywords", "")
        ])

        output = io.BytesIO()

        workbook.save(output)

        output.seek(0)

        return send_file(
            output,
            as_attachment=True,
            download_name="universal_scraper_data.xlsx",
            mimetype=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            )
        )

    except Exception as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500
