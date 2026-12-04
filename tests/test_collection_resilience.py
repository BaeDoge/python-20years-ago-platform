from types import SimpleNamespace

from twentyyears import cli
from twentyyears.db import Database


def _wiki_record(category="history", fingerprint="wiki-test-1"):
    return {
        "fingerprint": fingerprint,
        "category": category,
        "title": "A dated historical event",
        "summary": "A notable event happened on the target date.",
        "publisher": "Wikipedia community",
        "source_name": "WIKIPEDIA",
        "source_url": "https://en.wikipedia.org/wiki/December_4",
        "event_date": "2006-12-04",
        "date_accuracy": "PENDING",
        "verification_source_url": "https://en.wikipedia.org/wiki/December_4",
        "tags_json": '["Wikipedia"]',
        "raw_json": "{}",
    }


def test_wikipedia_records_are_saved_and_commons_is_searched_by_topic(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")

    class WorkingWikipedia:
        def __init__(self, user_agent):
            pass

        def search(self, target_date, category, limit):
            return [_wiki_record(category)]

    class TopicCommons:
        calls = []

        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category, related_record_id=None):
            self.calls.append((query, limit, category, related_record_id))
            return []

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "CommonsCollector", TopicCommons)

    db = Database(tmp_path / "wiki-first.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, image_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == 0
    assert text_count == 1
    assert image_count == 0
    assert failures == []
    record_id = db.rows("SELECT id FROM records WHERE source_name='WIKIPEDIA'")[0]["id"]
    assert TopicCommons.calls == [(f'"A dated historical event"', 2, "history", record_id)]
    db.close()


def test_wikipedia_text_is_kept_when_archive_times_out(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "true")

    class WorkingWikipedia:
        def __init__(self, user_agent):
            pass

        def search(self, target_date, category, limit):
            return [_wiki_record(category, "wiki-when-archive-fails")]

    class BrokenArchive:
        def __init__(self, user_agent):
            pass

        def search(self, query, year, rows, category):
            raise TimeoutError("archive blocked")

    class WorkingCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category, related_record_id=None):
            return []

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "InternetArchiveCollector", BrokenArchive)
    monkeypatch.setattr(cli, "CommonsCollector", WorkingCommons)

    db = Database(tmp_path / "wiki-survives-archive-failure.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, image_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == 0
    assert text_count == 1
    assert image_count == 0
    assert len(failures) == 1
    assert "Internet Archive" in failures[0]
    assert db.rows("SELECT title FROM records WHERE source_name='WIKIPEDIA'")[0]["title"] == "A dated historical event"
    db.close()


def test_topic_images_are_persisted_with_related_record_id(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")

    class WorkingWikipedia:
        def __init__(self, user_agent):
            pass

        def search(self, target_date, category, limit):
            return [_wiki_record(category, "wiki-image-topic")]

    class WorkingCommons:
        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category, related_record_id=None):
            return [{
                "fingerprint": "commons-linked-image",
                "title": "A dated historical event archival photograph",
                "description": "A related visual reference.",
                "source_name": "WIKIMEDIA_COMMONS",
                "category": category,
                "related_record_id": related_record_id,
                "source_page_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
                "image_url": "https://upload.wikimedia.org/example.jpg",
                "license_allowed": 1,
                "approved_for_use": 0,
                "image_date_status": "UNVERIFIED",
                "raw_json": "{}",
            }]

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "CommonsCollector", WorkingCommons)

    db = Database(tmp_path / "linked-image.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, image_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == 0
    assert text_count == 1
    assert image_count == 1
    assert failures == []
    row = db.rows(
        "SELECT category, related_record_id FROM image_assets WHERE fingerprint=?",
        ("commons-linked-image",),
    )[0]
    record_id = db.rows("SELECT id FROM records WHERE fingerprint=?", ("wiki-image-topic",))[0]["id"]
    assert row["category"] == "history"
    assert row["related_record_id"] == record_id
    db.close()


def test_archive_can_be_skipped_and_no_images_are_searched_without_topics(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")

    class WorkingWikipedia:
        def __init__(self, user_agent):
            pass

        def search(self, target_date, category, limit):
            return []

    class ArchiveMustNotRun:
        def __init__(self, user_agent):
            raise AssertionError("Archive was disabled")

    class CommonsMustNotRun:
        def __init__(self, user_agent):
            raise AssertionError("Commons topic search must wait for a discovered record")

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "InternetArchiveCollector", ArchiveMustNotRun)
    monkeypatch.setattr(cli, "CommonsCollector", CommonsMustNotRun)

    db = Database(tmp_path / "disabled-providers.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, image_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == text_count == image_count == 0
    assert failures == []
    db.close()
