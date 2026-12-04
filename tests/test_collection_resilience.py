from types import SimpleNamespace

from twentyyears import cli
from twentyyears.db import Database


def test_collection_continues_to_commons_when_archive_fails(tmp_path, monkeypatch):
    class BrokenArchive:
        def __init__(self, user_agent):
            pass

        def search(self, query, year, rows, category):
            raise TimeoutError("archive timed out")

    class WorkingCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit):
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

        def search(self, query, limit):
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
