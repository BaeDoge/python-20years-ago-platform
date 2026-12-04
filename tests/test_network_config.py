from twentyyears.network import image_timeout, source_timeout


def test_source_timeout_uses_environment(monkeypatch):
    monkeypatch.setenv("SOURCE_CONNECT_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("SOURCE_READ_TIMEOUT_SECONDS", "27")

    assert source_timeout() == (12, 27)


def test_image_timeout_has_independent_read_limit(monkeypatch):
    monkeypatch.setenv("SOURCE_CONNECT_TIMEOUT_SECONDS", "9")
    monkeypatch.setenv("SOURCE_IMAGE_READ_TIMEOUT_SECONDS", "75")

    assert image_timeout() == (9, 75)


def test_invalid_timeouts_fall_back_to_safe_defaults(monkeypatch):
    monkeypatch.setenv("SOURCE_CONNECT_TIMEOUT_SECONDS", "zero")
    monkeypatch.setenv("SOURCE_READ_TIMEOUT_SECONDS", "0")
    monkeypatch.setenv("SOURCE_IMAGE_READ_TIMEOUT_SECONDS", "-1")

    assert source_timeout() == (10, 30)
    assert image_timeout() == (10, 60)
