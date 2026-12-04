from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    publisher TEXT,
    source_name TEXT NOT NULL,
    source_url TEXT,
    published_at TEXT,
    event_date TEXT,
    period_start TEXT,
    period_end TEXT,
    date_accuracy TEXT NOT NULL DEFAULT 'UNKNOWN',
    verification_note TEXT,
    verification_source_url TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    raw_json TEXT NOT NULL DEFAULT '{}',
    collected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_records_event_date ON records(event_date);
CREATE INDEX IF NOT EXISTS idx_records_category ON records(category);

CREATE TABLE IF NOT EXISTS image_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    source_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'unknown',
    related_record_id INTEGER,
    source_page_url TEXT NOT NULL,
    image_url TEXT NOT NULL,
    local_path TEXT,
    artist TEXT,
    credit TEXT,
    license_short TEXT,
    license_url TEXT,
    license_allowed INTEGER NOT NULL DEFAULT 0,
    license_reason TEXT,
    approved_for_use INTEGER NOT NULL DEFAULT 0,
    review_note TEXT,
    image_taken_at TEXT,
    image_date_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    downloaded_at TEXT,
    raw_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_date TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    approval_note TEXT,
    content_json TEXT NOT NULL,
    model_name TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS card_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_id INTEGER NOT NULL REFERENCES drafts(id) ON DELETE CASCADE,
    slide_no INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(draft_id, slide_no)
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def initialize(self) -> None:
        self.conn.executescript(SCHEMA)
        # Upgrade databases created before image category tracking was added.
        image_columns = {
            row["name"] for row in self.conn.execute("PRAGMA table_info(image_assets)").fetchall()
        }
        if "category" not in image_columns:
            self.conn.execute(
                "ALTER TABLE image_assets ADD COLUMN category TEXT NOT NULL DEFAULT 'unknown'"
            )
        if "related_record_id" not in image_columns:
            self.conn.execute(
                "ALTER TABLE image_assets ADD COLUMN related_record_id INTEGER"
            )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_image_assets_category ON image_assets(category)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_image_assets_related_record ON image_assets(related_record_id)"
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def insert_record(self, item: dict[str, Any]) -> bool:
        keys = [
            "fingerprint", "category", "title", "summary", "publisher", "source_name",
            "source_url", "published_at", "event_date", "period_start", "period_end",
            "date_accuracy", "verification_note", "verification_source_url", "tags_json", "raw_json",
        ]
        values = [item.get(k) for k in keys]
        cur = self.conn.execute(
            f"INSERT OR IGNORE INTO records ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",
            values,
        )
        self.conn.commit()
        return cur.rowcount > 0

    def insert_image(self, item: dict[str, Any]) -> bool:
        keys = [
            "fingerprint", "title", "description", "source_name", "category", "related_record_id", "source_page_url", "image_url",
            "local_path", "artist", "credit", "license_short", "license_url", "license_allowed",
            "license_reason", "approved_for_use", "review_note", "image_taken_at", "image_date_status", "downloaded_at", "raw_json",
        ]
        cur = self.conn.execute(
            f"INSERT OR IGNORE INTO image_assets ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",
            [item.get(k) for k in keys],
        )
        inserted = cur.rowcount > 0
        enriched = False
        category = str(item.get("category") or "unknown")
        related_record_id = item.get("related_record_id")
        if not inserted and (category != "unknown" or related_record_id is not None):
            # Enrich legacy rows only where metadata is missing. Never replace
            # an established category or a previously assigned topic relation.
            update = self.conn.execute(
                """UPDATE image_assets
                   SET category=CASE WHEN category='unknown' THEN ? ELSE category END,
                       related_record_id=COALESCE(related_record_id, ?)
                   WHERE fingerprint=?
                     AND (category='unknown' OR (related_record_id IS NULL AND ? IS NOT NULL))""",
                (category, related_record_id, item.get("fingerprint"), related_record_id),
            )
            enriched = update.rowcount > 0
        self.conn.commit()
        return inserted or enriched

    def rows(self, query: str, params: tuple = ()) -> list[sqlite3.Row]:
        return list(self.conn.execute(query, params).fetchall())

    def insert_draft(self, target_date: str, category: str, title: str, content: dict, model_name: str, status: str = "DRAFT") -> int:
        cur = self.conn.execute(
            "INSERT INTO drafts (target_date, category, title, content_json, model_name, status) VALUES (?, ?, ?, ?, ?, ?)",
            (target_date, category, title, json.dumps(content, ensure_ascii=False), model_name, status),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def add_export(self, draft_id: int, slide_no: int, file_path: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO card_exports (draft_id, slide_no, file_path) VALUES (?, ?, ?)",
            (draft_id, slide_no, file_path),
        )
        self.conn.commit()
