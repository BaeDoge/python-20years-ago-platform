import sqlite3

from twentyyears.db import Database


def test_initialize_adds_category_and_topic_columns_to_legacy_image_table(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE image_assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fingerprint TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            description TEXT,
            source_name TEXT NOT NULL,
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
        )
        """
    )
    conn.commit()
    conn.close()

    db = Database(db_path)
    db.initialize()

    columns = {row["name"] for row in db.conn.execute("PRAGMA table_info(image_assets)")}
    assert "category" in columns
    assert "related_record_id" in columns
    db.close()


def test_new_image_table_includes_category_and_topic_columns(tmp_path):
    db = Database(tmp_path / "new.db")
    db.initialize()

    columns = {row["name"] for row in db.conn.execute("PRAGMA table_info(image_assets)")}
    assert "category" in columns
    assert "related_record_id" in columns

    db.close()


def test_duplicate_image_enriches_missing_category_and_topic_without_overwriting(tmp_path):
    db = Database(tmp_path / "enrich.db")
    db.initialize()

    legacy = {
        "fingerprint": "legacy-commons-item",
        "title": "Legacy Commons image",
        "source_name": "WIKIMEDIA_COMMONS",
        "category": "unknown",
        "related_record_id": None,
        "source_page_url": "https://commons.wikimedia.org/wiki/File:Legacy.jpg",
        "image_url": "https://upload.wikimedia.org/legacy.jpg",
        "license_allowed": 1,
        "approved_for_use": 0,
        "image_date_status": "UNVERIFIED",
        "raw_json": "{}",
    }
    assert db.insert_image(legacy) is True

    rediscovered = dict(legacy, category="history", related_record_id=37)
    assert db.insert_image(rediscovered) is True
    row = db.rows(
        "SELECT category, related_record_id FROM image_assets WHERE fingerprint=?",
        ("legacy-commons-item",),
    )[0]
    assert row["category"] == "history"
    assert row["related_record_id"] == 37

    conflicting = dict(legacy, category="sports", related_record_id=99)
    assert db.insert_image(conflicting) is False
    row = db.rows(
        "SELECT category, related_record_id FROM image_assets WHERE fingerprint=?",
        ("legacy-commons-item",),
    )[0]
    assert row["category"] == "history"
    assert row["related_record_id"] == 37
    db.close()
