from types import SimpleNamespace

from twentyyears import cli
from twentyyears.db import Database


def _wiki_record(category="history", fingerprint="wiki-test-1", *, accuracy="PENDING"):
    return {
        "fingerprint": fingerprint,
        "category": category,
        "title": "A dated historical event",
        "summary": "A notable event happened on the target date.",
        "publisher": "Wikipedia community",
        "source_name": "WIKIPEDIA",
        "source_url": "https://en.wikipedia.org/wiki/December_4",
        "event_date": "2006-12-04",
        "date_accuracy": accuracy,
        "verification_source_url": "https://en.wikipedia.org/wiki/December_4",
        "tags_json": '["Wikipedia"]',
        "raw_json": "{}",
    }


def test_wikipedia_records_are_saved_without_searching_commons_before_review(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")

    class WorkingWikipedia:
        def __init__(self, user_agent):
            pass

        def search(self, target_date, category, limit):
            return [_wiki_record(category)]

    class CommonsMustWaitForDateReview:
        calls = []

        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category, related_record_id=None):
            self.calls.append((query, limit, category, related_record_id))
            return []

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "CommonsCollector", CommonsMustWaitForDateReview)

    db = Database(tmp_path / "wiki-first.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == 0
    assert text_count == 1
    assert failures == []
    assert CommonsMustWaitForDateReview.calls == []
    assert db.rows("SELECT date_accuracy FROM records WHERE source_name='WIKIPEDIA'")[0]["date_accuracy"] == "PENDING"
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

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "InternetArchiveCollector", BrokenArchive)

    db = Database(tmp_path / "wiki-survives-archive-failure.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )

    assert archive_count == 0
    assert text_count == 1
    assert len(failures) == 1
    assert "Internet Archive" in failures[0]
    assert db.rows("SELECT title FROM records WHERE source_name='WIKIPEDIA'")[0]["title"] == "A dated historical event"
    db.close()


def test_topic_images_are_searched_and_persisted_only_after_date_review(tmp_path, monkeypatch):
    class TopicCommons:
        calls = []

        def __init__(self, user_agent):
            pass

        def search(self, query, limit, category, related_record_id=None):
            self.calls.append((query, limit, category, related_record_id))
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

    monkeypatch.setattr(cli, "CommonsCollector", TopicCommons)
    db = Database(tmp_path / "linked-image.db")
    db.initialize()
    record = _wiki_record("history", "wiki-image-topic", accuracy="EXACT")
    assert db.insert_record(record) is True
    record_id = db.rows(
        "SELECT id FROM records WHERE fingerprint=?", ("wiki-image-topic",)
    )[0]["id"]

    settings = SimpleNamespace(commons_user_agent="test-agent")
    image_count, failures = cli.collect_topic_images(db, settings, "2006-12-04", ["history"])

    assert image_count == 1
    assert failures == []
    assert TopicCommons.calls == [
        ("dated historical event notable happened target date", 5, "history", record_id)
    ]
    row = db.rows(
        "SELECT category, related_record_id FROM image_assets WHERE fingerprint=?",
        ("commons-linked-image",),
    )[0]
    assert row["category"] == "history"
    assert row["related_record_id"] == record_id
    db.close()


def test_pending_records_do_not_trigger_topic_image_search(tmp_path, monkeypatch):
    class CommonsMustNotRun:
        def __init__(self, user_agent):
            raise AssertionError("Commons must wait until records pass date triage")

    monkeypatch.setattr(cli, "CommonsCollector", CommonsMustNotRun)
    db = Database(tmp_path / "pending-record.db")
    db.initialize()
    assert db.insert_record(_wiki_record("history", "pending-topic", accuracy="PENDING"))

    image_count, failures = cli.collect_topic_images(
        db, SimpleNamespace(commons_user_agent="test-agent"), "2006-12-04", ["history"]
    )

    assert image_count == 0
    assert failures == []
    db.close()


def test_archive_can_be_skipped_and_no_images_are_searched_without_text_records(tmp_path, monkeypatch):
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
            raise AssertionError("Commons must wait for date-approved topics")

    monkeypatch.setattr(cli, "WikipediaCollector", WorkingWikipedia)
    monkeypatch.setattr(cli, "InternetArchiveCollector", ArchiveMustNotRun)
    monkeypatch.setattr(cli, "CommonsCollector", CommonsMustNotRun)

    db = Database(tmp_path / "disabled-providers.db")
    db.initialize()
    settings = SimpleNamespace(commons_user_agent="test-agent")

    archive_count, text_count, failures = cli.collect_category_sources(
        db, settings, "2006-12-04", ["history"]
    )
    image_count, image_failures = cli.collect_topic_images(db, settings, "2006-12-04", ["history"])

    assert archive_count == text_count == image_count == 0
    assert failures == []
    assert image_failures == []
    db.close()



def test_topic_image_query_uses_subject_terms_not_stop_words():
    assert cli._topic_image_query(
        "South Korea 3–1 Malaysia in men's team semifinals",
        "Badminton at the Asian Games 2006",
    ) == "South Korea 3 1 Malaysia men's team semifinals"
