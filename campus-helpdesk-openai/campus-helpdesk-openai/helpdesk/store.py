"""Ticket storage in SQLite. Plain Python: nothing here knows about AI."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "helpdesk.db"


def _connect():
    db = sqlite3.connect(os.getenv("HELPDESK_DB", str(DEFAULT)))
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY, title TEXT, category TEXT,"
        " priority TEXT, note TEXT, status TEXT DEFAULT 'open')"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS refunds (key TEXT PRIMARY KEY, student_id TEXT, credits INTEGER, reason TEXT)"
    )
    return db


def add_ticket(title: str, category: str, priority: str, note: str = "") -> str:
    with closing(_connect()) as db, db:
        row = db.execute(
            "INSERT INTO tickets (title, category, priority, note) VALUES (?, ?, ?, ?)",
            (title, category, priority, note),
        )
        return f"T-{row.lastrowid:04d}"


def find_ticket(ticket_id: str) -> dict | None:
    with closing(_connect()) as db:
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (int(ticket_id.split("-")[1]),)).fetchone()
        return dict(row) if row else None


def add_refund(key: str, student_id: str, credits: int, reason: str) -> bool:
    """Record a refund once. A repeat with the same key changes nothing and returns False."""
    with closing(_connect()) as db, db:
        row = db.execute("INSERT OR IGNORE INTO refunds VALUES (?, ?, ?, ?)", (key, student_id, credits, reason))
        return row.rowcount == 1


def count(table: str) -> int:
    assert table in {"tickets", "refunds"}
    with closing(_connect()) as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def recent(table: str, limit: int = 20) -> list[dict]:
    """Newest rows first, ready to show on the web page."""
    columns = {
        "tickets": "printf('T-%04d', id) AS id, title, category, priority, status",
        "refunds": "student_id, credits, reason",
    }[table]
    with closing(_connect()) as db:
        return [dict(r) for r in db.execute(f"SELECT {columns} FROM {table} ORDER BY rowid DESC LIMIT ?", (limit,))]
