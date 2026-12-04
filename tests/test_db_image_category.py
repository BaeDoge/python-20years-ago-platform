import sqlite3

from twentyyears.db import Database


def test_initialize_adds_category_column_to_existing_image_table(tmp_path):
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
    db.close()


def test_new_image_table_includes_category_by_default(tmp_path):
    db = Database(tmp_path / "new.db")
    db.initialize()

    columns = {row["name"] for row in db.conn.execute("PRAGMA table_info(image_assets)")}
    assert "category" in columns

    db.close()
