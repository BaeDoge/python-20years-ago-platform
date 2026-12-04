import tempfile
import unittest
from pathlib import Path

from twentyyears.db import Database
from twentyyears.editorial import validate_draft
from twentyyears.sources.commons import assess_license
from twentyyears.sources.csv_importer import import_csv


class PipelineTests(unittest.TestCase):
    def test_cp949_csv_dates_start_as_pending_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "news.csv"
            csv_path.write_bytes(
                "제목,일자,발생일,언론사,요약,원문URL,날짜검증상태\n테스트,2006.12.04,2006년 12월 3일,신문,요약,https://example.com/item,EXACT\n".encode("cp949")
            )
            records = import_csv(csv_path, "history")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["published_at"], "2006-12-04")
            self.assertEqual(records[0]["event_date"], "2006-12-03")
            self.assertEqual(records[0]["date_accuracy"], "PENDING")

            db = Database(tmp_path / "test.db")
            db.initialize()
            self.assertTrue(db.insert_record(records[0]))
            self.assertFalse(db.insert_record(records[0]))
            self.assertEqual(db.rows("SELECT date_accuracy FROM records")[0][0], "PENDING")
            db.close()

    def test_license_allowlist(self):
        self.assertTrue(assess_license("Public domain", "")[0])
        self.assertTrue(assess_license("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")[0])
        self.assertTrue(assess_license("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/")[0])
        self.assertFalse(assess_license("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/")[0])
        self.assertFalse(assess_license("CC BY-ND 4.0", "https://creativecommons.org/licenses/by-nd/4.0/")[0])
        self.assertFalse(assess_license("GFDL", "https://www.gnu.org/copyleft/fdl.html")[0])

    def test_ready_draft_requires_five_slides(self):
        slides = [{"title": f"카드{i}", "body": "본문", "evidence_record_ids": [1]} for i in range(5)]
        record = {"id": 1, "date_accuracy": "EXACT", "event_date": "2006-12-03"}
        validate_draft({"target_date": "2006-12-03", "category": "history", "status": "ready", "slides": slides},
                       "2006-12-03", "history", [record], [])
        with self.assertRaises(ValueError):
            validate_draft({"target_date": "2006-12-03", "category": "history", "status": "ready", "slides": slides[:2]},
                           "2006-12-03", "history", [record], [])

    def test_year_only_cannot_be_labelled_as_today(self):
        record = {"id": 1, "date_accuracy": "YEAR_ONLY", "event_date": "2006-01-01", "published_at": None}
        slides = [{"title": "20년 전 오늘", "body": "그 시절의 모습", "date_label": "2006년 당시", "evidence_record_ids": [1]}]
        with self.assertRaises(ValueError):
            validate_draft({"target_date": "2006-12-03", "category": "history", "status": "ready", "slides": slides * 5},
                           "2006-12-03", "history", [record], [])

    def test_period_requires_period_label(self):
        record = {"id": 1, "date_accuracy": "PERIOD", "period_start": "2006-11-27", "period_end": "2006-12-03"}
        slides = [{"title": "그 주의 기록", "body": "당시의 모습", "date_label": "2006-11-27", "evidence_record_ids": [1]}] * 5
        with self.assertRaises(ValueError):
            validate_draft({"target_date": "2006-12-03", "category": "history", "status": "ready", "slides": slides},
                           "2006-12-03", "history", [record], [])


if __name__ == "__main__":
    unittest.main()
