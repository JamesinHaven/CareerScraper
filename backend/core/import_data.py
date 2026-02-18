import pandas as pd
import sqlite3
import os
import uuid
import sys

# Configuration
DB_PATH = "career.db"
EXCEL_PATH = "../data/JobSummary.xlsx"


def import_companies(file_path=None):
    if not file_path:
        file_path = EXCEL_PATH

    if not os.path.exists(file_path):
        print(f"Error: File not found at {file_path}")
        return 0

    print(f"Connecting to database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create table if not exists
    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS companies (
        company_id TEXT PRIMARY KEY,
        name TEXT,
        career_url TEXT,
        last_scraped TIMESTAMP,
        status TEXT
    )"""
    )

    try:
        df = pd.read_excel(file_path)
    except Exception as e:
        print(f"Error reading Excel file: {e}")
        conn.close()
        return 0

    count = 0
    # Expected columns: 'name', 'career_url'
    for _, row in df.iterrows():
        name = str(row.get("name", "")).strip()
        url = str(row.get("career_url", "")).strip()

        if not name or not url or name == "nan" or url == "nan":
            continue

        # Check if exists by URL
        cursor.execute(
            "SELECT company_id FROM companies WHERE career_url=?", (url,)
        )
        existing = cursor.fetchone()

        if existing:
            print(f"Skipping existing: {name}")
        else:
            cid = str(uuid.uuid4())
            cursor.execute(
                "INSERT INTO companies (company_id, name, career_url, status) VALUES (?, ?, ?, 'pending')",
                (cid, name, url),
            )
            print(f"Imported: {name}")
            count += 1

    conn.commit()
    conn.close()
    print(f"Done. Imported {count} new companies.")
    return count


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else EXCEL_PATH
    import_companies(path)
