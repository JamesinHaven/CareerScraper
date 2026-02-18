# backend/app.py (refactored)
import os
import sys
import asyncio
import uuid
import time
import json
from typing import Dict, Optional, List
import sqlite3

# Fix for Windows asyncio loop policy (needed for Playwright subprocesses)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI, HTTPException, Header, Query, Body, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import shutil
from import_data import import_companies

from playwright.async_api import async_playwright, Browser, BrowserContext, Page

# Configuration
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
APP_TOKEN = os.getenv("APP_TOKEN", "changeme")
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "5"))
TASK_TTL = int(os.getenv("TASK_TTL", "600"))
NAV_TIMEOUT = int(os.getenv("NAV_TIMEOUT", "30000"))
DB_PATH = os.getenv("DB_PATH", "career.db")

# Standard Pagination Selectors (Chinese & English)
PAGINATION_SELECTORS = [
    "text=下一页",
    "text='下一页'",
    "text=下页",
    "text='下页'",
    "text=下一頁",  # Traditional Chinese
    "text=Next",
    'a:has-text("下一页")',
    'button:has-text("下一页")',
    '.page a:has-text("下一页")',
    '.pagination a:has-text("下一页")',
    '[class*="page"]:has-text("下一页")',
    '[class*="pageitem nextpage"]',
    ".pageitem.nextpage",
    "text='>'",
    "text=' > '",
    "text='»'",
    '[aria-label*="next" i]',
    '[aria-label="Next"]',
    '[data-testid*="next" i]',
    '[title="下一页"]',
    'li[title="下一页"]',
    ".ant-pagination-next",
    ".next",
    ".layui-laypage-next",
    '[class*="next-page"]',
    '[class*="pagination"] [class*="next"]',
    '[class*="Pagination-forward"]',
    '[class*="pagination"] [class*="forward"]',
    "img[src*='three.svg']",
    "img[onclick*='goPage']",
    '[rel="next"]',
]

# FastAPI app
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN] if FRONTEND_ORIGIN != "*" else ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory task registry
TASKS: Dict[str, Dict] = {}
TASKS_LOCK = asyncio.Lock()


# SQLite init
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # jobs table
    c.execute(
        """
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY,
        company TEXT, source_url TEXT, job_title TEXT, location TEXT, department TEXT, launch_date TEXT, expiry_date TEXT, apply_url TEXT, description TEXT, raw_json TEXT, scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )"""
    )
    # Migrate existing DB: add launch_date, expiry_date if missing
    for col in ("launch_date", "expiry_date"):
        try:
            c.execute(f"ALTER TABLE jobs ADD COLUMN {col} TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # column already exists
    # companies table - simplified, no assigned_to
    c.execute(
        """
    CREATE TABLE IF NOT EXISTS companies (
        company_id TEXT PRIMARY KEY,
        name TEXT,
        career_url TEXT,
        last_scraped TIMESTAMP,
        status TEXT
    )"""
    )
    conn.commit()
    conn.close()


init_db()

# Playwright Global State
_playwright = None
_browser: Optional[Browser] = None
_cleanup_task: Optional[asyncio.Task] = None


async def startup_playwright():
    global _playwright, _browser
    _playwright = await async_playwright().start()
    try:
        # Launch with anti-detection settings
        _browser = await _playwright.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",  # Hide automation
            ],
        )
    except Exception as e:
        print(f"Failed to launch browser: {e}")
        # non-fatal? strict failure if browser is critical
        raise e


# Helpers
def require_app_token(x_app_token: str = Header(None)):
    if x_app_token != APP_TOKEN:
        raise HTTPException(status_code=401, detail="invalid app token")


async def cleanup_expired_tasks():
    while True:
        now = time.time()
        keys_to_close = []
        async with TASKS_LOCK:
            for k, v in list(TASKS.items()):
                if not v.get("alive"):
                    continue
                if now - v.get("created_at", 0) > TASK_TTL:
                    keys_to_close.append(k)
        for k in keys_to_close:
            try:
                t = TASKS.get(k)
                if t:
                    await t["page"].close()
                    await t["context"].close()
                    t["alive"] = False
                    print(f"Cleaned up expired task {k}")
            except Exception:
                pass
        await asyncio.sleep(30)


@app.on_event("startup")
async def on_startup():
    global _cleanup_task
    await startup_playwright()
    _cleanup_task = asyncio.create_task(cleanup_expired_tasks())


@app.on_event("shutdown")
async def on_shutdown():
    global _playwright, _browser, _cleanup_task
    if _cleanup_task:
        _cleanup_task.cancel()
        try:
            await _cleanup_task
        except asyncio.CancelledError:
            pass
    if _browser:
        await _browser.close()
    if _playwright:
        await _playwright.stop()


# Models
class StartTaskReq(BaseModel):
    company: str
    start_url: str


class FetchUrlReq(BaseModel):
    url: str


class ClickReq(BaseModel):
    selector: str


class NextPageReq(BaseModel):
    pass


class StoreJobsReq(BaseModel):
    jobs: list


class CompanyCreateReq(BaseModel):
    name: str
    career_url: str


# --- Endpoints ---


@app.get("/companies")
async def get_companies(x_app_token: str = Header(None)):
    """List all companies."""
    require_app_token(x_app_token)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT company_id, name, career_url, last_scraped, status FROM companies ORDER BY name"
    )
    rows = cur.fetchall()
    conn.close()
    res = [
        {
            "company_id": r[0],
            "name": r[1],
            "career_url": r[2],
            "last_scraped": r[3],
            "status": r[4],
        }
        for r in rows
    ]
    return {"companies": res}


@app.post("/company/create")
async def company_create(req: CompanyCreateReq, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    company_id = str(uuid.uuid4())
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    # check exact URL duplicates
    cur.execute(
        "SELECT company_id FROM companies WHERE career_url=?", (req.career_url,)
    )
    if cur.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="career_url already exists")

    cur.execute(
        "INSERT INTO companies (company_id, name, career_url, status) VALUES (?, ?, ?, 'pending')",
        (company_id, req.name, req.career_url),
    )
    conn.commit()
    conn.close()
    return {"company_id": company_id, "status": "created"}


@app.get("/company/check_local")
async def company_check_local(q: str = Query(...), x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    likeq = f"%{q}%"
    cur.execute(
        "SELECT company_id, name, career_url, status FROM companies WHERE name LIKE ? LIMIT 10",
        (likeq,),
    )
    rows = cur.fetchall()
    conn.close()
    results = [
        {
            "company_id": r[0],
            "name": r[1],
            "career_url": r[2],
            "status": r[3],
        }
        for r in rows
    ]
    return {"local_matches": results}


@app.post("/companies/upload")
async def upload_companies(
    file: UploadFile = File(...), x_app_token: str = Header(None)
):
    require_app_token(x_app_token)
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Only Excel files are supported")

    # Save temp file
    temp_path = f"temp_{uuid.uuid4()}_{file.filename}"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Run import
        count = import_companies(temp_path)
        return {"success": True, "count": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/task/start")
async def start_task(req: StartTaskReq, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    
    # Remove existing jobs for this company before starting fresh
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("DELETE FROM jobs WHERE company=?", (req.company,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error clearing previous jobs: {e}")

    async with TASKS_LOCK:
        active = sum(1 for t in TASKS.values() if t.get("alive"))
        if active >= MAX_CONCURRENT:
            raise HTTPException(status_code=429, detail="server busy")

        task_id = str(uuid.uuid4())

        # Create context with anti-detection settings
        context = await _browser.new_context(
            locale="zh-CN",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            extra_http_headers={
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
        )

        page = await context.new_page()

        # Remove webdriver flag to avoid detection
        await page.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """
        )

        try:
            await page.goto(
                req.start_url, timeout=NAV_TIMEOUT, wait_until="domcontentloaded"
            )
            await asyncio.sleep(2.0)  # wait a bit for JS
        except Exception as e:
            try:
                await page.close()
                await context.close()
            except Exception:
                pass
            raise HTTPException(status_code=500, detail=f"navigation_error: {e}")

        TASKS[task_id] = {
            "context": context,
            "page": page,
            "company": req.company,
            "start_url": req.start_url,
            "created_at": time.time(),
            "alive": True,
        }
        return {"task_id": task_id}


@app.get("/task/{task_id}/page")
async def get_task_page(task_id: str, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t or not t.get("alive"):
        raise HTTPException(status_code=404, detail="task not found")
    try:
        page: Page = t["page"]
        # Basic content extraction
        # We try to get content that matters.
        html = await page.content()  # Get full HTML is safest for DeepSeek to parse
        return {"html": html, "url": page.url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/task/{task_id}/fetch-url")
async def task_fetch_url(
    task_id: str, body: FetchUrlReq, x_app_token: str = Header(None)
):
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t or not t.get("alive"):
        raise HTTPException(status_code=404, detail="task not found")
    page: Page = t["page"]
    try:
        await page.goto(body.url, timeout=NAV_TIMEOUT, wait_until="domcontentloaded")
        await asyncio.sleep(2.0)
        html = await page.content()
        return {"html": html, "url": page.url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/task/{task_id}/click")
async def task_click(task_id: str, body: ClickReq, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t or not t.get("alive"):
        raise HTTPException(status_code=404, detail="task not found")
    page: Page = t["page"]
    selector = body.selector

    # Auto-fix common LLM mistakes:
    # 1. :contains() -> :has-text() (jQuery-style to Playwright)
    if ":contains(" in selector:
        selector = selector.replace(":contains(", ":has-text(")

    # 2. Handle Playwright text selector format
    # The frontend instructs to use "text=..." format, which is Playwright's native text selector
    # This format is already correct and doesn't need conversion
    # Examples: "text=下一页", "text='下一页'" (exact match with quotes)

    try:
        print(f"[Backend] Clicking selector: {selector}")

        # First, try to wait for the selector to be available
        try:
            await page.wait_for_selector(selector, timeout=5000, state="visible")
            print(f"[Backend] Selector found and visible: {selector}")
        except Exception as e:
            print(
                f"[Backend] Warning: wait_for_selector failed ({e}). Proceeding anyway..."
            )

        # Get initial state for SPA detection
        initial_html_hash = hash(await page.content())
        initial_url = page.url
        print(f"[Backend] Initial state captured (URL: {initial_url})")

        # Try normal click first (best for JS events)
        try:
            # For SPAs, we need to wait for network idle after click
            # Use Promise.all to handle both click and potential navigation
            await page.click(selector, timeout=5000)
            print("[Backend] Click executed successfully.")
        except Exception as e:
            print(f"[Backend] Normal click failed ({e}). Retrying with force=True...")
            # Force click (bypass overlays/visibility checks)
            try:
                await page.click(selector, timeout=NAV_TIMEOUT, force=True)
                print("[Backend] Force click executed.")
            except Exception as e2:
                # Last resort: try with JavaScript click
                print(
                    f"[Backend] Force click also failed ({e2}). Trying JavaScript click..."
                )
                element = await page.query_selector(selector)
                if element:
                    await element.evaluate("el => el.click()")
                    print("[Backend] JavaScript click executed.")
                else:
                    raise Exception(f"Element not found with selector: {selector}")

        # Wait for page changes (works for both traditional navigation AND SPAs)
        print("[Backend] Waiting for page updates...")

        # Strategy 1: Wait for network to be idle (catches AJAX requests)
        try:
            await page.wait_for_load_state("networkidle", timeout=10000)
            print("[Backend] Network idle detected.")
        except Exception as e:
            print(f"[Backend] Network idle timeout ({e}), continuing...")

        # Strategy 2: Additional wait for DOM mutations to settle
        await asyncio.sleep(3.0)

        # Check what changed
        final_url = page.url
        final_html_hash = hash(await page.content())

        if final_url != initial_url:
            print(f"[Backend] URL changed: {initial_url} → {final_url}")
        elif final_html_hash != initial_html_hash:
            print(f"[Backend] SPA detected: URL unchanged but content updated")
        else:
            print(f"[Backend] Warning: No changes detected after click")

        html = await page.content()
        return {"html": html, "url": final_url}

    except Exception as e:
        print(f"[Backend] Click Error: {e}")
        # Provide more detailed error information
        raise HTTPException(
            status_code=500, detail=f"Click failed for selector '{selector}': {str(e)}"
        )


@app.post("/task/{task_id}/next-page")
async def task_next_page(task_id: str, x_app_token: str = Header(None)):
    """
    Manually try to find and click the next page button using a known list of selectors.
    Returns: {"success": bool, "message": str, "url": str}
    """
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t or not t.get("alive"):
        raise HTTPException(status_code=404, detail="task not found")

    page: Page = t["page"]

    print(f"\n[Backend] Attempting manual pagination for task {task_id}")

    # 1. Identify valid selector
    working_selector = None
    for selector in PAGINATION_SELECTORS:
        try:
            element = await page.query_selector(selector)
            if element and await element.is_visible():
                print(f"[Backend] Found visible pagination element: {selector}")
                working_selector = selector
                break
        except Exception:
            continue

    if not working_selector:
        print("[Backend] No visible pagination selectors found.")
        return {
            "success": False,
            "message": "No pagination element found",
            "url": page.url,
        }

    # 2. Click and wait
    try:
        initial_url = page.url
        try:
            # Capture initial state for SPA detection
            initial_content = await page.evaluate("() => document.body.innerText")
            initial_hash = hash(initial_content)
        except:
            initial_hash = None

        print(f"[Backend] Clicking: {working_selector}")

        # Click with a promise race to handle navigation
        # Note: We don't force wait_for_navigation because SPAs might not trigger it
        await page.click(working_selector, timeout=5000)

        # 3. Wait for changes
        print("[Backend] Waiting for page load/network idle...")
        try:
            await page.wait_for_load_state("networkidle", timeout=10000)
        except:
            print("[Backend] Network idle timeout, continuing...")

        await asyncio.sleep(3.0)  # parsing safety buffer

        final_url = page.url

        # Check for changes
        content_changed = False
        try:
            final_content = await page.evaluate("() => document.body.innerText")
            final_hash = hash(final_content)
            content_changed = final_hash != initial_hash
        except:
            pass

        if final_url != initial_url:
            msg = f"URL changed: {initial_url} -> {final_url}"
            print(f"[Backend] Success: {msg}")
            return {"success": True, "message": msg, "url": final_url}
        elif content_changed:
            msg = "SPA content changed (URL same)"
            print(f"[Backend] Success: {msg}")
            return {"success": True, "message": msg, "url": final_url}
        else:
            msg = "Click succeeded but no content change detected"
            print(f"[Backend] Warning: {msg}")
            return {"success": False, "message": msg, "url": final_url}

    except Exception as e:
        print(f"[Backend] Pagination click failed: {e}")
        return {"success": False, "message": str(e), "url": page.url}


@app.post("/task/{task_id}/store-jobs")
async def store_jobs(task_id: str, body: StoreJobsReq, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="task not found")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    stored = 0
    for j in body.jobs:
        try:
            # Basic validation
            if not j.get("job_title"):
                continue

            cur.execute(
                """
                INSERT INTO jobs (company, source_url, job_title, location, department, launch_date, expiry_date, apply_url, description, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    t.get("company"),
                    j.get("source_url"),
                    j.get("job_title"),
                    j.get("location"),
                    j.get("department"),
                    j.get("launch_date"),
                    j.get("expiry_date"),
                    j.get("apply_url"),
                    j.get("description"),
                    json.dumps(j, ensure_ascii=False),
                ),
            )
            stored += 1
        except Exception as e:
            # print(f"Error storing job: {e}")
            continue
    conn.commit()
    conn.close()

    # Update company status
    try:
        conn2 = sqlite3.connect(DB_PATH)
        cur2 = conn2.cursor()
        cur2.execute(
            "UPDATE companies SET last_scraped=CURRENT_TIMESTAMP, status=? WHERE company_id IN (SELECT company_id FROM companies WHERE name=?)",
            ("ok", t.get("company")),
        )
        conn2.commit()
        conn2.close()
    except Exception:
        pass

    return {"stored": stored}


@app.post("/task/{task_id}/close")
async def close_task(task_id: str, x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    t = TASKS.get(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="task not found")
    try:
        await t["page"].close()
        await t["context"].close()
    except Exception:
        pass
    t["alive"] = False
    return {"ok": True}


@app.post("/tasks/clear")
async def clear_all_tasks(x_app_token: str = Header(None)):
    require_app_token(x_app_token)
    async with TASKS_LOCK:
        count = 0
        for k, v in TASKS.items():
            if v.get("alive"):
                try:
                    await v["page"].close()
                    await v["context"].close()
                    v["alive"] = False
                    count += 1
                except Exception:
                    pass
        return {"cleared": count}


@app.get("/jobs")
async def get_jobs(
    company: Optional[str] = None, limit: int = 100, x_app_token: str = Header(None)
):
    require_app_token(x_app_token)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if company:
        cur.execute(
            "SELECT id, company, job_title, location, apply_url, scraped_at, department, description, source_url, launch_date, expiry_date FROM jobs WHERE company=? ORDER BY scraped_at DESC LIMIT ?",
            (company, limit),
        )
    else:
        cur.execute(
            "SELECT id, company, job_title, location, apply_url, scraped_at, department, description, source_url, launch_date, expiry_date FROM jobs ORDER BY scraped_at DESC LIMIT ?",
            (limit,),
        )
    rows = cur.fetchall()
    conn.close()
    resp = [
        {
            "id": r[0],
            "company": r[1],
            "job_title": r[2],
            "location": r[3],
            "apply_url": r[4],
            "scraped_at": r[5],
            "department": r[6],
            "description": r[7],
            "source_url": r[8],
            "launch_date": r[9],
            "expiry_date": r[10],
        }
        for r in rows
    ]
    return {"rows": resp}


@app.get("/health")
async def health():
    return {"ok": True}
