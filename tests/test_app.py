from unittest.mock import patch

from twentyyears.app import _ask_category


def test_ask_category_accepts_index():
    with patch("builtins.input", side_effect=["3"]):
        assert _ask_category() == "entertainment"


def test_ask_category_accepts_code():
    with patch("builtins.input", side_effect=["sports"]):
        assert _ask_category() == "sports"


def test_ask_category_accepts_all():
    with patch("builtins.input", side_effect=["0"]):
        assert _ask_category(allow_all=True) == "all"
