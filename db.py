from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DB_PATH = Path("data") / "outreach.db"

STATUSES = [
    "new",
    "message prepared",
    "sent manually",
    "connected",
    "replied",
    "meeting planned",
    "skip",
]

CATEGORIES = [
    "investor",
    "pilot contact",
    "strategic partner",
    "multiplier",
    "technical builder",
    "academic",
    "low relevance",
]

CONTACT_FIELDS = [
    "first_name",
    "last_name",
    "title",
    "company",
    "linkedin_url",
    "email",
    "location",
    "source",
    "notes",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL DEFAULT '',
                last_name TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                company TEXT NOT NULL DEFAULT '',
                linkedin_url TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                relevance_score INTEGER NOT NULL DEFAULT 0,
                category TEXT NOT NULL DEFAULT 'low relevance',
                status TEXT NOT NULL DEFAULT 'new',
                connection_message TEXT NOT NULL DEFAULT '',
                long_message TEXT NOT NULL DEFAULT '',
                follow_up_message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def normalize_contact(data: dict[str, Any]) -> dict[str, str]:
    return {field: str(data.get(field, "") or "").strip() for field in CONTACT_FIELDS}


def add_contact(data: dict[str, Any], score: int, category: str) -> int:
    contact = normalize_contact(data)
    timestamp = now_iso()
    values = [
        contact["first_name"],
        contact["last_name"],
        contact["title"],
        contact["company"],
        contact["linkedin_url"],
        contact["email"],
        contact["location"],
        contact["source"],
        contact["notes"],
        score,
        category,
        "new",
        timestamp,
        timestamp,
    ]
    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO contacts (
                first_name, last_name, title, company, linkedin_url, email,
                location, source, notes, relevance_score, category, status,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        return int(cursor.lastrowid)


def list_contacts(
    status: str = "",
    category: str = "",
    query: str = "",
) -> list[sqlite3.Row]:
    clauses: list[str] = []
    params: list[str] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if query:
        like = f"%{query}%"
        clauses.append(
            """
            (
                first_name LIKE ? OR last_name LIKE ? OR title LIKE ? OR
                company LIKE ? OR location LIKE ? OR notes LIKE ?
            )
            """
        )
        params.extend([like] * 6)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as conn:
        return conn.execute(
            f"""
            SELECT * FROM contacts
            {where}
            ORDER BY
                CASE WHEN status = 'skip' THEN 1 ELSE 0 END,
                relevance_score DESC,
                updated_at DESC
            """,
            params,
        ).fetchall()


def get_contact(contact_id: int) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()


def update_status(contact_id: int, status: str) -> None:
    if status not in STATUSES:
        raise ValueError(f"Unknown status: {status}")
    with connect() as conn:
        conn.execute(
            "UPDATE contacts SET status = ?, updated_at = ? WHERE id = ?",
            (status, now_iso(), contact_id),
        )


def save_messages(
    contact_id: int,
    connection_message: str,
    long_message: str,
    follow_up_message: str,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            UPDATE contacts
            SET connection_message = ?,
                long_message = ?,
                follow_up_message = ?,
                status = CASE WHEN status = 'new' THEN 'message prepared' ELSE status END,
                updated_at = ?
            WHERE id = ?
            """,
            (connection_message, long_message, follow_up_message, now_iso(), contact_id),
        )


def update_contact_score(contact_id: int, score: int, category: str) -> None:
    with connect() as conn:
        conn.execute(
            """
            UPDATE contacts
            SET relevance_score = ?, category = ?, updated_at = ?
            WHERE id = ?
            """,
            (score, category, now_iso(), contact_id),
        )


def delete_contact(contact_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))


def all_contacts() -> list[sqlite3.Row]:
    with connect() as conn:
        return conn.execute("SELECT * FROM contacts ORDER BY relevance_score DESC, id DESC").fetchall()
