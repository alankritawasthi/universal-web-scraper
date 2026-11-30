
// ==========================================
// UNIVERSAL WEB SCRAPER
// Main Frontend JavaScript
// ==========================================


// ==========================================
// GLOBAL VARIABLES
// ==========================================

let scrapedData = null;
let crawlData = [];


// ==========================================
// HELPER FUNCTIONS
// ==========================================

function getElement(id) {
    return document.getElementById(id);
}


function setStatus(message, color = "#8B1D3F") {
    const status = getElement("status");

    if (status) {
        status.textContent = message;
        status.style.color = color;
    }
}


function setCrawlStatus(message, color = "#8B1D3F") {
    const status = getElement("crawlStatus");

    if (status) {
        status.textContent = message;
        status.style.color = color;
    }
}


function createListItem(text, parent) {
    const li = document.createElement("li");
    li.textContent = text || "No text available";
    parent.appendChild(li);
}


// ==========================================
// 1. SINGLE PAGE SCRAPING
// ==========================================


async function startScraping() {

    const url = getElement("websiteUrl")?.value.trim();
    const button = getElement("scrapeButton");

    if (!url) {
        setStatus("Please enter a website URL.", "red");
        return;
    }

    let parsedUrl;

    try {
        parsedUrl = new URL(url);
    } catch {
        setStatus("Please enter a valid URL.", "red");
        return;
    }

    if (!["http:", "https:"].includes(parsedUrl.protocol)) {
        setStatus("Only HTTP and HTTPS URLs are supported.", "red");
        return;
    }

    try {

        button.disabled = true;
        button.textContent = "Scraping...";

        setStatus("Fetching website data...");

        const response = await fetch("/api/scrape", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                url: url
            })

        });

        const result = await response.json();

        if (!response.ok || !result.success) {

            let errorMessage = result.error || "Scraping failed.";

            if (result.error_type === "website_fetch_error") {

                const statusCode = result.upstream_status;

                if (statusCode === 403) {
                    errorMessage = "Access denied. This website does not allow scraping.";
                } 
                else if (statusCode === 404) {
                    errorMessage = "Page not found. Please check the website URL.";
                } 
                else if (statusCode === 500) {
                    errorMessage = "The website server encountered an error.";
                } 
                else if (statusCode === 503) {
                    errorMessage = "The website is temporarily unavailable.";
                }

            } 
            else if (result.error_type === "invalid_url") {
                errorMessage = "Please enter a valid HTTP or HTTPS URL.";
            } 
            else if (result.error_type === "internal_error") {
                errorMessage = "An internal error occurred. Please try again.";
            }

            throw new Error(errorMessage);
        }

        scrapedData = result.data;

        displayResults(scrapedData);

        getElement("results").classList.remove("hidden");

        setStatus("Website scraped successfully!", "green");

        loadHistory();

    } catch (error) {

        console.error("Scraping error:", error);

        setStatus(error.message, "red");

    } finally {

        button.disabled = false;
        button.textContent = "Start Scraping";

    }
}



// ==========================================
// 2. DISPLAY SCRAPING RESULTS
// ==========================================

function displayResults(data) {

    if (!data) return;

    // Website title

    getElement("titleResult").textContent =
        data.title || "No title found";


    // Headings

    const headingList = getElement("headingResult");

    headingList.innerHTML = "";

    (data.headings || []).forEach(heading => {

        createListItem(heading, headingList);

    });


    // Links

    const linkList = getElement("linkResult");

    linkList.innerHTML = "";

    (data.links || []).forEach(link => {

        const li = document.createElement("li");

        const anchor = document.createElement("a");

        anchor.textContent = link.text || link.url;
        anchor.href = link.url;

        anchor.target = "_blank";
        anchor.rel = "noopener noreferrer";

        li.appendChild(anchor);

        linkList.appendChild(li);

    });


    // Paragraphs

    const paragraphList = getElement("paragraphResult");

    paragraphList.innerHTML = "";

    (data.paragraphs || []).forEach(paragraph => {

        createListItem(paragraph, paragraphList);

    });


    // SEO Metadata

    const metadata = data.metadata || {};

    getElement("metadataDescription").textContent =
        metadata.description || "No description found";

    getElement("metadataKeywords").textContent =
        metadata.keywords || "No keywords found";


    // HTML Tables

    displayTables(data.tables || []);


    // Images

    displayImages(data.images || []);

}


// ==========================================
// 3. DISPLAY TABLES
// ==========================================

function displayTables(tables) {

    const container = getElement("tableResult");

    if (!container) return;

    container.innerHTML = "";

    if (!tables.length) {

        container.textContent = "No tables found.";

        return;
    }

    tables.forEach((table, index) => {

        const heading = document.createElement("h4");

        heading.textContent = `Table ${index + 1}`;

        container.appendChild(heading);

        const tableElement = document.createElement("table");

        const thead = document.createElement("thead");
        const tbody = document.createElement("tbody");

        const headerRow = document.createElement("tr");

        (table.headers || []).forEach(header => {

            const th = document.createElement("th");

            th.textContent = header;

            headerRow.appendChild(th);

        });

        thead.appendChild(headerRow);

        (table.rows || []).forEach(row => {

            const tr = document.createElement("tr");

            row.forEach(cell => {

                const td = document.createElement("td");

                td.textContent = cell;

                tr.appendChild(td);

            });

            tbody.appendChild(tr);

        });

        tableElement.appendChild(thead);
        tableElement.appendChild(tbody);

        container.appendChild(tableElement);

    });

}


// ==========================================
// 4. DISPLAY IMAGES
// ==========================================

function displayImages(images) {

    const container = getElement("imageResult");

    if (!container) return;

    container.innerHTML = "";

    if (!images.length) {

        container.textContent = "No images found.";

        return;
    }

    images.forEach(image => {

        const wrapper = document.createElement("div");

        wrapper.className = "image-item";

        const img = document.createElement("img");

        img.src = image.url;

        img.alt = image.alt || "Scraped image";

        img.loading = "lazy";

        img.style.maxWidth = "180px";

        img.style.height = "auto";

        const link = document.createElement("a");

        link.href = image.url;

        link.textContent = "Open Image";

        link.target = "_blank";

        link.rel = "noopener noreferrer";

        wrapper.appendChild(img);
        wrapper.appendChild(link);

        container.appendChild(wrapper);

    });

}


// ==========================================
// 5. SINGLE PAGE DATA EXPORT
// CSV / EXCEL / JSON
// ==========================================

async function exportData(format) {

    if (!scrapedData) {

        alert("Please scrape a website before exporting.");

        return;
    }

    try {

        const response = await fetch("/api/export", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                format: format,

                data: scrapedData

            })

        });

        if (!response.ok) {

            let message = "Export failed.";

            try {

                const error = await response.json();

                message = error.error || error.message || message;

            } catch {
                // Response was not JSON.
            }

            throw new Error(message);

        }

        const blob = await response.blob();

        downloadFile(blob, `scraped_data.${format}`);

    } catch (error) {

        console.error("Export error:", error);

        alert(error.message);

    }

}


// ==========================================
// 6. DOWNLOAD FILE HELPER
// ==========================================

function downloadFile(blob, filename) {

    const url = window.URL.createObjectURL(blob);

    const anchor = document.createElement("a");

    anchor.href = url;

    anchor.download = filename;

    document.body.appendChild(anchor);

    anchor.click();

    anchor.remove();

    window.URL.revokeObjectURL(url);

}


// ==========================================
// 7. MULTI-PAGE WEBSITE SCRAPING
// ==========================================


async function startCrawling() {

    const urlInput = document.getElementById("crawlUrl");
    const maxPagesInput = document.getElementById("maxPages");
    const crawlButton = document.getElementById("crawlButton");

    const progressPanel = document.getElementById("crawlProgress");
    const progressMessage = document.getElementById("progressMessage");
    const progressStatus = document.getElementById("progressStatus");
    const progressCount = document.getElementById("progressCount");
    const progressBar = document.getElementById("progressBar");
    const currentPage = document.getElementById("currentPage");
    const processedPages = document.getElementById("processedPages");
    const failedPagesElement = document.getElementById("failedPages");

    const url = urlInput.value.trim();
    const maxPages = Number(maxPagesInput.value);

    // Validate inputs
    if (!url) {
        alert("Please enter a website URL.");
        return;
    }

    if (!Number.isInteger(maxPages) || maxPages < 1 || maxPages > 20) {
        alert("Please enter a page limit between 1 and 20.");
        return;
    }

    // Reset previous crawling data
    crawlData = [];

    let failedCount = 0;
    let failedPageMessages = [];
    let completed = false;

    // Reset progress panel
    progressPanel.classList.remove("hidden");

    progressMessage.textContent = "Connecting to website...";
    progressStatus.textContent = "Starting";
    progressCount.textContent = `0 / ${maxPages}`;
    progressBar.style.width = "0%";
    currentPage.textContent = "Waiting...";
    processedPages.textContent = "0";
    failedPagesElement.textContent = "0";

    // Disable button during crawling
    crawlButton.disabled = true;
    crawlButton.textContent = "Crawling...";

    const crawlStatus = document.getElementById("crawlStatus");

    if (crawlStatus) {
        crawlStatus.textContent = "Starting website crawl...";
    }

    try {

        // Send POST request and receive streaming response
        const response = await fetch("/api/crawl/stream", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                url: url,
                max_pages: maxPages
            })
        });

        // Handle backend validation errors
        if (!response.ok) {

            const errorData = await response.json();

            throw new Error(
                errorData.error || "Unable to start crawling."
            );
        }

        if (!response.body) {
            throw new Error("Streaming response is not supported.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";

        // Handle each progress event
        function handleProgressEvent(info) {

            switch (info.event) {

                case "crawl_started":

                    progressStatus.textContent = "In progress";
                    progressMessage.textContent = "Website crawling started.";
                    break;

                case "page_started":

                    progressStatus.textContent = "In progress";

                    currentPage.textContent =
                        `Page ${info.page_number}`;

                    progressMessage.textContent =
                        `Scraping: ${info.current_url}`;

                    break;

                case "page_completed": {

                    const scraped = info.pages_scraped || 0;
                    const processed = info.pages_processed || 0;

                    const percentage = Math.min(
                        (scraped / maxPages) * 100,
                        100
                    );

                    progressCount.textContent =
                        `${scraped} / ${maxPages}`;

                    progressBar.style.width = `${percentage}%`;

                    processedPages.textContent = processed;

                    progressMessage.textContent =
                        `Successfully scraped: ${info.title || "Untitled Page"}`;

                    break;
                }

               



case "page_failed":

    failedCount++;

    failedPagesElement.textContent = failedCount;

    processedPages.textContent =
        info.pages_processed || 0;

    const failedUrl =
        info.current_url || "Unknown page";

    const failureReason =
        info.error || "Unknown error";

    const failureDetails =
        `${failedUrl} — ${failureReason}`;

    failedPageMessages.push(failureDetails);

    progressMessage.textContent =
        `Failed: ${failureDetails}`;

    break;





                case "crawl_completed":

    completed = true;

    crawlData = info.results || [];

    const totalScraped = crawlData.length;
    const totalProcessed = info.total_processed || 0;

    const progressHeading =
        document.getElementById("progressHeading");

    progressHeading.textContent = "Crawling Completed";

    progressStatus.textContent =
        failedCount > 0 ? "Completed with errors" : "Completed";

    progressMessage.textContent =
    failedCount > 0
        ? `Crawling finished with ${failedCount} failed page(s). Details: ${failedPageMessages.join(" | ")}`
        : "All accessible pages were scraped successfully.";

    progressCount.textContent =
        `${totalScraped} / ${maxPages}`;

    // Crawling is finished, so progress reaches 100%.
    progressBar.style.width = "100%";

    processedPages.textContent = totalProcessed;

    // Display final results
    displayCrawlResults(crawlData);

    document.getElementById(
        "crawlResults"
    ).classList.remove("hidden");

    if (crawlStatus) {
        crawlStatus.textContent =
            `Crawling completed. ${totalScraped} pages scraped.`;
    }

    break;

                    

                case "crawl_error":

                    progressStatus.textContent = "Error";

                    progressMessage.textContent =
                        info.error || "An unexpected crawling error occurred.";

                    if (crawlStatus) {
                        crawlStatus.textContent =
                            progressMessage.textContent;
                    }

                    break;
            }
        }

        // Read streaming response
        while (true) {

            const { value, done } = await reader.read();

            if (done) {
                break;
            }

            buffer += decoder.decode(value, {
                stream: true
            });

            // Support both Windows and Unix line endings
            buffer = buffer.replace(/\r\n/g, "\n");

            // Process complete SSE messages
            let boundary;

            while ((boundary = buffer.indexOf("\n\n")) !== -1) {

                const message = buffer.slice(0, boundary);

                buffer = buffer.slice(boundary + 2);

                const dataLines = message
                    .split("\n")
                    .filter(line => line.startsWith("data:"))
                    .map(line => line.slice(5).trim());

                if (dataLines.length > 0) {

                    const eventData = dataLines.join("\n");

                    try {

                        const info = JSON.parse(eventData);

                        handleProgressEvent(info);

                    } catch (error) {

                        console.error(
                            "Unable to process progress event:",
                            error
                        );
                    }
                }
            }
        }

        // Process any remaining buffered event
        buffer += decoder.decode();
        buffer = buffer.replace(/\r\n/g, "\n");

        if (buffer.trim()) {

            const dataLines = buffer
                .split("\n")
                .filter(line => line.startsWith("data:"))
                .map(line => line.slice(5).trim());

            if (dataLines.length > 0) {

                const info = JSON.parse(dataLines.join("\n"));

                handleProgressEvent(info);
            }
        }

        if (!completed) {

            throw new Error(
                "The crawling connection ended before completion."
            );
        }

    } catch (error) {

        console.error("Crawling error:", error);

        progressStatus.textContent = "Error";
        progressMessage.textContent = error.message;

        if (crawlStatus) {
            crawlStatus.textContent = error.message;
        }

    } finally {

        // Re-enable button
        crawlButton.disabled = false;
        crawlButton.textContent = "Start Crawling";

    }
}



// ==========================================
// 8. DISPLAY MULTI-PAGE RESULTS
// ==========================================

function displayCrawlResults(pages) {

    const container = getElement("crawlPageResults");

    if (!container) return;

    container.innerHTML = "";

    if (!pages.length) {

        container.textContent = "No pages were scraped.";

        return;
    }

    pages.forEach((page, index) => {

        const data = page.data || page;

        const card = document.createElement("div");

        card.className = "result-card";

        const heading = document.createElement("h3");

        heading.textContent =
            `Page ${index + 1}: ${data.title || "Untitled Page"}`;

        const url = document.createElement("p");

        url.textContent = `URL: ${page.url || data.url || "Not available"}`;

        const headings = document.createElement("p");

        headings.textContent =
            `Headings Found: ${(data.headings || []).length}`;

        const paragraphs = document.createElement("p");

        paragraphs.textContent =
            `Paragraphs Found: ${(data.paragraphs || []).length}`;

        const links = document.createElement("p");

        links.textContent =
            `Links Found: ${(data.links || []).length}`;

        card.appendChild(heading);
        card.appendChild(url);
        card.appendChild(headings);
        card.appendChild(paragraphs);
        card.appendChild(links);

        container.appendChild(card);

    });

}


// ==========================================
// 9. MULTI-PAGE DATA EXPORT
// ==========================================

async function exportCrawlData(format) {

    if (!crawlData || crawlData.length === 0) {

        alert("Please scrape multiple pages before exporting.");

        return;
    }

    try {

        const response = await fetch("/api/export/crawl", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                format: format,

                pages: crawlData

            })

        });

        if (!response.ok) {

            let message = "Multi-page export failed.";

            try {

                const error = await response.json();

                message = error.error || message;

            } catch {
                // Response was not JSON.
            }

            throw new Error(message);

        }

        const blob = await response.blob();

        downloadFile(blob, `multi_page_scraped_data.${format}`);

    } catch (error) {

        console.error("Multi-page export error:", error);

        alert(error.message);

    }

}


// ==========================================
// 10. SCRAPING HISTORY
// ==========================================

async function loadHistory() {

    const container = getElement("historyList");

    if (!container) return;

    container.textContent = "Loading scraping history...";

    try {

        const response = await fetch("/api/history");

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(result.error || "Unable to load history.");

        }

        container.innerHTML = "";

        const history = result.history || [];

        if (history.length === 0) {

            container.textContent = "No scraping history available.";

            return;
        }

        history.forEach(record => {

            const card = document.createElement("div");

            card.className = "result-card";

            const title = document.createElement("h3");

            title.textContent = record.title || "Untitled Website";

            const url = document.createElement("p");

            url.textContent = record.url;

            const date = document.createElement("p");

            date.textContent = record.created_at || "";

            const viewButton = document.createElement("button");

            viewButton.textContent = "View Details";

            viewButton.addEventListener("click", () => {

                viewHistory(record.id);

            });

            const deleteButton = document.createElement("button");

            deleteButton.textContent = "Delete";

            deleteButton.addEventListener("click", () => {

                deleteHistoryRecord(record.id);

            });

            card.appendChild(title);
            card.appendChild(url);
            card.appendChild(date);
            card.appendChild(viewButton);
            card.appendChild(deleteButton);

            container.appendChild(card);

        });

    } catch (error) {

        console.error("History error:", error);

        container.textContent = error.message;

    }

}


// ==========================================
// 11. VIEW SAVED HISTORY DETAILS
// ==========================================

async function viewHistory(recordId) {

    try {

        const response = await fetch(`/api/history/${recordId}`);

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(result.error || "Unable to load record.");

        }

        const record = result.record;

        let data = record.scraped_data;

        if (typeof data === "string") {

            data = JSON.parse(data);

        }

        data = data || {};

        getElement("historyDetails").classList.remove("hidden");

        getElement("historyUrl").textContent = record.url || "";

        getElement("historyTitle").textContent =
            data.title || record.title || "";

        // Headings

        const headings = getElement("historyHeadings");

        headings.innerHTML = "";

        (data.headings || []).forEach(item => {

            createListItem(item, headings);

        });

        // Links

        const links = getElement("historyLinks");

        links.innerHTML = "";

        (data.links || []).forEach(item => {

            const li = document.createElement("li");

            const anchor = document.createElement("a");

            anchor.textContent = item.text || item.url;

            anchor.href = item.url;

            anchor.target = "_blank";

            anchor.rel = "noopener noreferrer";

            li.appendChild(anchor);

            links.appendChild(li);

        });

        // Paragraphs

        const paragraphs = getElement("historyParagraphs");

        paragraphs.innerHTML = "";

        (data.paragraphs || []).forEach(item => {

            createListItem(item, paragraphs);

        });

        getElement("historyDetails").scrollIntoView({

            behavior: "smooth"

        });

    } catch (error) {

        console.error("History details error:", error);

        alert(error.message);

    }

}


// ==========================================
// 12. DELETE HISTORY RECORD
// ==========================================

async function deleteHistoryRecord(recordId) {

    const confirmed = confirm(
        "Are you sure you want to delete this scraping record?"
    );

    if (!confirmed) return;

    try {

        const response = await fetch(`/api/history/${recordId}`, {

            method: "DELETE"

        });

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(result.error || "Unable to delete record.");

        }

        alert("History record deleted successfully.");

        const details = getElement("historyDetails");

        if (details) {
            details.classList.add("hidden");
        }

        loadHistory();

    } catch (error) {

        console.error("Delete history error:", error);

        alert(error.message);

    }

}


// ==========================================
// 13. SEARCH EXTRACTED RESULTS
// ==========================================

function searchResults() {

    const searchInput = getElement("resultSearch");

    if (!searchInput) return;

    const searchText = searchInput.value.toLowerCase().trim();

    const cards = document.querySelectorAll("#results .result-card");

    cards.forEach(card => {

        const content = card.textContent.toLowerCase();

        card.style.display =
            content.includes(searchText) ? "" : "none";

    });

}


// ==========================================
// 14. CLEAR SEARCH
// ==========================================

function clearSearch() {

    const searchInput = getElement("resultSearch");

    if (!searchInput) return;

    searchInput.value = "";

    searchResults();

}


// ==========================================
// 15. INITIALIZE APPLICATION
// ==========================================

document.addEventListener("DOMContentLoaded", () => {

    // Search functionality

    const searchInput = getElement("resultSearch");

    if (searchInput) {

        searchInput.addEventListener("input", searchResults);

    }

    // Clear search

    const clearButton = getElement("clearSearch");

    if (clearButton) {

        clearButton.addEventListener("click", clearSearch);

    }

    // Load scraping history

    loadHistory();

    console.log("Universal Web Scraper initialized successfully.");

});


// ==========================================
// MAKE FUNCTIONS AVAILABLE TO HTML
// ==========================================

window.startScraping = startScraping;
window.exportData = exportData;
window.startCrawling = startCrawling;
window.exportCrawlData = exportCrawlData;
window.loadHistory = loadHistory;
window.viewHistory = viewHistory;
window.deleteHistoryRecord = deleteHistoryRecord;
window.searchResults = searchResults;
window.clearSearch = clearSearch;

// Close saved scraping details and return to history

function closeHistoryDetails() {

    const detailsSection = document.getElementById("historyDetails");
    const historySection = document.querySelector(".history-section");

    // Hide selected website details
    detailsSection.classList.add("hidden");

    // Show scraping history again
    historySection.style.display = "block";

    // Scroll back to history
    historySection.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}

// Search and filter scraping history

function filterHistory() {

    const searchInput = document.getElementById("historySearch");

    const searchValue = searchInput.value.toLowerCase();

    const historyList = document.getElementById("historyList");

    const historyItems = historyList.children;

    for (let item of historyItems) {

        const itemText = item.textContent.toLowerCase();

        if (itemText.includes(searchValue)) {

            item.style.display = "";

        } else {

            item.style.display = "none";

        }
    }
}