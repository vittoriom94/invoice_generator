"""SQLite storage for e-invoice settings and drafts.

One file, by default ../data/invoice_generator.db (relative to src/, the app's working directory).
In Docker that is /app/data, a named volume, so it survives deploys.
"""

import datetime
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass

from models.einvoice import EInvoiceSettings

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS einvoice_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    number INTEGER NOT NULL,
    display_number TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    invoice_date TEXT NOT NULL,
    total TEXT NOT NULL,
    invoice_json TEXT NOT NULL,
    salary TEXT NOT NULL,
    pdf BLOB,
    pdf_filename TEXT,
    filename TEXT,
    xml BLOB,
    issues TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'draft',
    check_result TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (year, number)
);
"""

EINVOICE_SETTINGS_KEY = "einvoice"


def database_path() -> str:
    return os.getenv("DATABASE_PATH", "../data/invoice_generator.db")


@contextmanager
def connect():
    path = database_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


# ---------- settings ----------


def get_einvoice_settings() -> EInvoiceSettings | None:
    """Saved settings, or None if the settings page was never saved."""
    with connect() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (EINVOICE_SETTINGS_KEY,)
        ).fetchone()
    return EInvoiceSettings.model_validate_json(row["value"]) if row else None


def save_einvoice_settings(settings: EInvoiceSettings, conn: sqlite3.Connection | None = None):
    sql = (
        "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at"
    )
    params = (EINVOICE_SETTINGS_KEY, settings.model_dump_json(), _now())
    if conn is not None:
        conn.execute(sql, params)
        return
    with connect() as own:
        own.execute(sql, params)


# ---------- drafts ----------


@dataclass
class Draft:
    id: int
    year: int
    number: int
    display_number: str
    period_start: str
    period_end: str
    invoice_date: str
    total: str
    invoice_json: str
    salary: str
    pdf: bytes | None
    pdf_filename: str | None
    filename: str | None
    xml: bytes | None
    issues: list[str]
    status: str
    check_result: dict | None
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Draft:
        data = dict(row)
        data["issues"] = json.loads(data["issues"] or "[]")
        data["check_result"] = json.loads(data["check_result"]) if data["check_result"] else None
        return cls(**data)


def list_drafts() -> list[Draft]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM einvoice_drafts ORDER BY year DESC, number DESC"
        ).fetchall()
    return [Draft.from_row(r) for r in rows]


def get_draft(draft_id: int) -> Draft | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM einvoice_drafts WHERE id = ?", (draft_id,)).fetchone()
    return Draft.from_row(row) if row else None


def find_open_draft(period_start: str, period_end: str) -> Draft | None:
    """A not-yet-sent draft for the same period, so regenerating reuses its number."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM einvoice_drafts WHERE period_start = ? AND period_end = ? "
            "AND status = 'draft' ORDER BY id DESC LIMIT 1",
            (period_start, period_end),
        ).fetchone()
    return Draft.from_row(row) if row else None


def reserve_number(conn: sqlite3.Connection, settings: EInvoiceSettings, year: int) -> int:
    """Take the next invoice number for `year` and advance the counter in the saved settings."""
    number = settings.next_number if settings.next_number_year == year else 1
    taken = {
        r["number"]
        for r in conn.execute("SELECT number FROM einvoice_drafts WHERE year = ?", (year,))
    }
    while number in taken:
        number += 1
    settings.next_number = number + 1
    settings.next_number_year = year
    save_einvoice_settings(settings, conn)
    return number


def insert_draft(conn: sqlite3.Connection, **fields) -> int:
    fields = {**fields, "created_at": _now(), "updated_at": _now()}
    fields["issues"] = json.dumps(fields.get("issues", []))
    columns = ", ".join(fields)
    placeholders = ", ".join("?" for _ in fields)
    cur = conn.execute(
        f"INSERT INTO einvoice_drafts ({columns}) VALUES ({placeholders})", tuple(fields.values())
    )
    return cur.lastrowid


def update_draft(draft_id: int, conn: sqlite3.Connection | None = None, **fields):
    fields = {**fields, "updated_at": _now()}
    if "issues" in fields:
        fields["issues"] = json.dumps(fields["issues"])
    if "check_result" in fields and fields["check_result"] is not None:
        fields["check_result"] = json.dumps(fields["check_result"])
    assignments = ", ".join(f"{k} = ?" for k in fields)
    sql = f"UPDATE einvoice_drafts SET {assignments} WHERE id = ?"
    params = (*fields.values(), draft_id)
    if conn is not None:
        conn.execute(sql, params)
        return
    with connect() as own:
        own.execute(sql, params)


def delete_draft(draft_id: int) -> bool:
    """Delete a draft that was not marked as sent. Returns False if nothing was deleted."""
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM einvoice_drafts WHERE id = ? AND status = 'draft'", (draft_id,)
        )
    return cur.rowcount > 0
