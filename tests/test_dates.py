import unittest
from datetime import date
from twentyyears.dates import twenty_years_before, normalize_date


class DateTests(unittest.TestCase):
    def test_twenty_years_before(self):
        self.assertEqual(twenty_years_before(date(2026, 12, 3)), date(2006, 12, 3))
        self.assertEqual(twenty_years_before(date(2024, 2, 29)), date(2004, 2, 29))
        self.assertEqual(twenty_years_before(date(2025, 2, 28)), date(2005, 2, 28))

    def test_normalize_date(self):
        self.assertEqual(normalize_date("20061203"), "2006-12-03")
        self.assertEqual(normalize_date("2006.12.03"), "2006-12-03")
        self.assertEqual(normalize_date("2006년 12월 3일"), "2006-12-03")
        self.assertIsNone(normalize_date("not-a-date"))


if __name__ == "__main__":
    unittest.main()
