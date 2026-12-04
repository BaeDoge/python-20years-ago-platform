import truststore

from twentyyears.network import enable_system_cert_store, image_timeout, source_timeout
from twentyyears.sources.commons import assess_license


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


def test_system_certificate_store_is_enabled_by_default(monkeypatch):
    monkeypatch.delenv("TWENTY_YEARS_USE_SYSTEM_CERT_STORE", raising=False)
    calls = []
    monkeypatch.setattr(truststore, "inject_into_ssl", lambda: calls.append(True))

    assert enable_system_cert_store() is True
    assert calls == [True]


def test_system_certificate_store_can_be_disabled(monkeypatch):
    monkeypatch.setenv("TWENTY_YEARS_USE_SYSTEM_CERT_STORE", "false")
    calls = []
    monkeypatch.setattr(truststore, "inject_into_ssl", lambda: calls.append(True))

    assert enable_system_cert_store() is False
    assert calls == []


def test_commons_accepts_cc_by_and_cc_by_sa():
    assert assess_license("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")[0]
    assert assess_license("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/")[0]
