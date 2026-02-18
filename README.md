# Job Hunting Career Scraper

[中文版 (Chinese Version)](./README_CN.md)

> **"I realized how many jobs are actually hidden from major platforms like BOSS and Liepin. This app was built to bypass the noise and scrap jobs directly from the source of truth—corporate career portals. First-hand, no fake posts, and designed to be even easier to use than OpenClaw."**

A modern, high-performance job hunting automation tool designed to scrape and track job postings from various corporate career portals. Built with **FastAPI**, **Playwright**, and a sleek **Glassmorphism** UI.

## 🚀 Features

- **Automated Scraping**: Leverages Playwright to navigate complex JS-heavy career websites.
- **Smart Pagination**: Automatically detects and handles pagination for various layouts.
- **Task Management**: In-memory task registry for handling multiple concurrent scrapers.
- **Data Import**: Batch import companies and career URLs via Excel/CSV.
- **Clean UI**: Premium, professional interface with interactive logs and real-time status updates.
- **SQLite Storage**: Persistent storage for companies and harvested job listings.
- **Cross-Platform**: Easy-to-use batch scripts for Windows environments.

---

## 🛠️ Tech Stack

### Backend

- **Framework**: FastAPI (Python)
- **Browser Automation**: Playwright
- **Database**: SQLite (via `aiosqlite`)
- **JSON Validation**: Pydantic
- **Data Processing**: Pandas (for Excel imports)

### Frontend

- **Structure**: Semantic HTML5
- **Styling**: Vanilla CSS (Modern design patterns, Glassmorphism, Google Fonts - Inter/Outfit)
- **Logic**: Vanilla JavaScript
- **Icons**: Lucide Icons

---

## 📁 Project Structure

```text
jobhunting/
├── backend/
│   ├── core/
│   │   ├── app.py              # Main FastAPI application
│   │   ├── import_data.py      # Excel/CSV import utility
│   │   ├── run_backend.py      # Entry point for backend
│   │   ├── requirements.txt    # Python dependencies
│   │   └── career.db           # SQLite database
│   ├── debug_pagination.py     # Utility for testing selectors
│   └── venv/                   # Python virtual environment
├── frontend/
│   └── index.html              # Single-page application UI
├── backend.bat                 # Windows script to start backend
├── frontend.bat                # Windows script to open frontend
└── README.md                   # You are here!
```

---

## 🏁 Getting Started

### Prerequisites

- [Python 3.9+](https://www.python.org/downloads/)
- [Node.js](https://nodejs.org/) (optional, if you need npm tools)
- Playwright browsers: `playwright install chromium`

### Setup

1. **Clone the repository**:

   ```bash
   git clone <repository-url>
   cd jobhunting
   ```

2. **Backend Setup**:
   Create a virtual environment and install dependencies:

   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r core/requirements.txt
   playwright install chromium
   ```

3. **Initialize Database**:
   The database will automatically initialize on first run. To import initial data:
   ```bash
   cd core
   python import_data.py ../data/JobSummary.xlsx
   ```

---

## 🏃 Running the Application

### Using Batch Scripts (Windows Recommended)

- **Start Backend**: Double-click `backend.bat`. This starts the Uvicorn server at `http://localhost:8000`.
- **Open Frontend**: Double-click `frontend.bat`. This opens the UI in your default browser.

### Manual Start

**Backend**:

```bash
cd backend/core
python run_backend.py
```

**Frontend**:
Simply open `frontend/index.html` in any modern web browser.

---

## 📖 Usage Guide

The **Career Harvester** web interface is designed for simplicity and power.

### 1. Authentication

Upon opening the application, you will be prompted for a **DeepSeek API Key**. This key is used by the AI to parse the HTML structure of various websites and extract consistent job data. The key is stored only in your session.

### 2. Managing Targets

- **Individual Add**: Click **+ NEW** to manually add a company name and its recruitment portal URL.
- **Batch Import**: Click **IMPORT** to upload an Excel file. The file should contain columns for `name` and `career_url`.

### 3. Scraping Controls

- **Max Pages**: Use the slider to set a depth limit for each scraper (default 100, up to 500).
- **Start Single**: Click the 🔄 icon on a company card to start scraping that specific company.
- **Run All**: Click **RUN ALL QUEUES** to sequence through every company in your list automatically.
- **Pause/Stop**: While a task is running, you can pause or completely stop the process using the control bar.

### 4. Viewing & Exporting Results

- **Real-time Logs**: Watch the bottom terminal to see Playwright navigating pages and the AI extracting jobs.
- **Job Table**: View extracted titles, locations, and dates. Click **REFRESH** to pull the latest from the database.
- **Export**: Click **EXPORT XLSX** to download all currently visible job data into a spreadsheet for tracking.

---

## 🛰️ API Endpoints

The backend provides several RESTful endpoints (protected by `X-App-Token` header):

- `GET /companies`: Retrieve all tracked companies.
- `POST /company/create`: Add a new company manually.
- `POST /companies/upload`: Bulk upload via Excel (expects `name` and `career_url` columns).
- `POST /task/start`: Start a new Playwright task for a company.
- `GET /task/{task_id}/page`: Fetch current page content (HTML/URL).
- `POST /task/{task_id}/click`: Click a specific selector (supports Playwright & custom types).
- `POST /task/{task_id}/next-page`: Automated "Next Page" attempt using internal rules.
- `POST /task/{task_id}/store-jobs`: Bulk save scraped job objects to SQLite.
- `POST /tasks/clear`: Gracefully close all active browser instances.
- `GET /jobs`: Query stored jobs with optional company filtering.
- `GET /health`: Simple status check.

---

| `DB_PATH` | Path to SQLite database file | `career.db` |

### 💰 Token Usage & Cost

Since the tool sends the full HTML content of recruitment pages to DeepSeek for high-accuracy parsing, it consumes a significant number of tokens.

- **Estimated Cost**: Approximately **0.4 RMB per page** (based on live testing).
- **Tip**: You can use the "Max Pages" slider to control your budget for each company.

---

## 🤖 Automation Strategy

The system is engineered to bypass common bot-detection mechanisms:

- **Stealth Initialization**: Disables `navigator.webdriver` and uses custom user-agents.
- **SPA Resilience**: Handles single-page applications by tracking DOM mutations and network idle states instead of just URL changes.
- **Smart Clicker**: Implements a 3-tier clicking strategy (Normal Click → Force Click → JavaScript Evaluation).
- **Rule-based Pagination**: Contains a pre-defined list of 60+ common pagination selectors (Chinese/English/Icons) for zero-config navigation.

---

## 📊 Database Schema

### `companies` Table

Tracks targeted corporate career portals.

- `company_id`: UUID primary key.
- `name`: Human-readable company name.
- `career_url`: The entry point for scraping.
- `status`: Tracking status (`pending`, `ok`, `error`).
- `last_scraped`: ISO timestamp.

### `jobs` Table

Stores harvested job listings.

- `company`: Source company name.
- `job_title`: Extracted title.
- `location`: Office/Region.
- `department`: Functional area.
- `launch_date` / `expiry_date`: Posting timeline.
- `source_url`: URL of the specific posting.
- `apply_url`: Direct application link.
- `raw_json`: All scraped data stored for future-proofing.

---

## 📝 Design Aesthetics

The frontend uses a modern **Glassmorphism** design system:

- **Typography**: "Outfit" and "Inter" from Google Fonts.
- **Color Palette**: Deep dark backgrounds (`#0f172a`) with lush indigo/violet accents.
- **UI Components**:
  - Interactive log-stream terminal.
  - Glass-panel cards for company management.
  - Scrollable, high-density data tables.
  - Vibrant status indicators.

---

## 🗺️ Roadmap & Future Plans (TODO)

- [ ] **Infinite Scroll Support**: Handle pages that auto-load jobs on scroll instead of traditional pagination.
- [ ] **Shared Task Infrastructure**: Deploy to a small server cluster with a shared task mechanism (decentralization) to share API costs among active users.
- [ ] **Multi-Agent Coordination**: Enable multiple scrapers to collaborate on large-scale talent hunting.

---

## ☕ Support & Sponsorship

If this project has helped you find your next big opportunity, consider supporting its development! I am happy to take donations or sponsorship to keep the project alive and build out the shared infrastructure.

---

## 🛡️ License

[MIT License](LICENSE)
