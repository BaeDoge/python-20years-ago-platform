from types import SimpleNamespace

from twentyyears import cli
from twentyyears.db import Database


def test_collection_continues_to_commons_when_archive_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("ENABLE_INTERNET_ARCHIVE", raising=False)
    class BrokenArchive:
        def __init__(self, user_agent):
            pass

        def search(self, query, year, rows, category):
            raise TimeoutError("archive timed out")

    class WorkingCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category="unknown"):
            return []

    monkeypatch.setattr(cli, "InternetArchiveCollector", BrokenArchive)
    monkeypatch.setattr(cli, "CommonsCollector", WorkingCommons)

    db = Database(tmp_path / "test.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    records, images, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert records == 0
    assert images == 0
    assert len(failures) == 1
    assert "Internet Archive" in failures[0]
    db.close()


def test_collection_saves_archive_results_when_commons_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("ENABLE_INTERNET_ARCHIVE", raising=False)
    class WorkingArchive:
        def __init__(self, user_agent):
            pass

        def search(self, query, year, rows, category):
            return [{
                "fingerprint": "archive-test-1",
                "category": category,
                "title": "Sample archived item",
                "source_name": "INTERNET_ARCHIVE",
                "source_url": "https://archive.org/details/sample",
                "date_accuracy": "UNKNOWN",
                "tags_json": "[]",
                "raw_json": "{}",
            }]

    class BrokenCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category="unknown"):
            raise TimeoutError("commons timed out")

    monkeypatch.setattr(cli, "InternetArchiveCollector", WorkingArchive)
    monkeypatch.setattr(cli, "CommonsCollector", BrokenCommons)

    db = Database(tmp_path / "test.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    records, images, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert records == 1
    assert images == 0
    assert len(failures) == 1
    assert "Wikimedia Commons" in failures[0]
    assert db.rows("SELECT title FROM records")[0]["title"] == "Sample archived item"
    db.close()



def test_commons_images_are_saved_with_their_category(tmp_path):
    db = Database(tmp_path / "category.db")
    db.initialize()
    item = {
        "fingerprint": "image-category-test",
        "title": "Seoul 2006 image",
        "source_name": "WIKIMEDIA_COMMONS",
        "category": "history",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:Seoul.jpg",
        "image_url": "https://upload.wikimedia.org/seoul.jpg",
        "license_allowed": 1,
        "approved_for_use": 0,
        "image_date_status": "UNVERIFIED",
        "raw_json": "{}",
    }

    assert db.insert_image(item) is True
    row = db.rows("SELECT category FROM image_assets WHERE fingerprint=?", ("image-category-test",))[0]
    assert row["category"] == "history"
    db.close()


def test_collection_skips_archive_when_disabled(tmp_path, monkeypatch):
    class ArchiveMustNotRun:
        def __init__(self, user_agent):
            raise AssertionError("Archive was disabled")

    class WorkingCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category="unknown"):
            return []

    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")
    monkeypatch.setattr(cli, "InternetArchiveCollector", ArchiveMustNotRun)
    monkeypatch.setattr(cli, "CommonsCollector", WorkingCommons)

    db = Database(tmp_path / "disabled-archive.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    records, images, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert records == 0
    assert images == 0
    assert failures == []
    db.close()


def test_image_auto_use_requires_exact_target_day():
    from twentyyears.cli import _image_date_matches_target

    assert _image_date_matches_target("2006-12-04 15:30:00", "2006-12-04")
    assert _image_date_matches_target("2006:12:04 15:30:00", "2006-12-04")
    assert not _image_date_matches_target("2006-12-05 15:30:00", "2006-12-04")
    assert not _image_date_matches_target("2006-12-04", "2006-12-05")
    assert not _image_date_matches_target("", "2006-12-04")
