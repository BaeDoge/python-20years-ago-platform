from unittest.mock import patch

from twentyyears.app import _ask_category, _choose_csv


def test_ask_category_accepts_index():
    with patch("builtins.input", side_effect=["3"]):
        assert _ask_category() == "entertainment"


def test_ask_category_accepts_code():
    with patch("builtins.input", side_effect=["sports"]):
        assert _ask_category() == "sports"


def test_choose_csv_accepts_default_inbox_file(tmp_path, monkeypatch):
    inbox = tmp_path / "data" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "news.csv").write_text("title\nhello\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with patch("builtins.input", side_effect=["1"]):
        assert _choose_csv() == "data/inbox/news.csv"
