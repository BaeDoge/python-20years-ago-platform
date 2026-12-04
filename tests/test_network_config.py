import pytest
import truststore

from twentyyears.network import (
    enable_system_cert_store,
    image_timeout,
    source_timeout,
    ssl_verify,
)
from twentyyears.sources.commons import CommonsCollector, assess_license
from twentyyears.sources.internet_archive import InternetArchiveCollector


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


def test_ssl_verification_defaults_to_enabled(monkeypatch):
    monkeypatch.delenv("SOURCE_SSL_VERIFY", raising=False)
    assert ssl_verify() is True


def test_ssl_verification_can_be_disabled_explicitly(monkeypatch):
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")
    with pytest.warns(RuntimeWarning, match="TLS server certificates and hostnames are NOT verified"):
        assert ssl_verify() is False


def test_invalid_ssl_verification_value_fails_closed(monkeypatch):
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "maybe")
    with pytest.warns(RuntimeWarning, match="certificate verification remains enabled"):
        assert ssl_verify() is True


def test_collectors_apply_ssl_verification_setting(monkeypatch):
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")
    with pytest.warns(RuntimeWarning):
        commons = CommonsCollector("test-agent")
    with pytest.warns(RuntimeWarning):
        archive = InternetArchiveCollector("test-agent")
    assert commons.session.verify is False
    assert archive.session.verify is False


def test_collectors_verify_certificates_by_default(monkeypatch):
    monkeypatch.delenv("SOURCE_SSL_VERIFY", raising=False)
    commons = CommonsCollector("test-agent")
    archive = InternetArchiveCollector("test-agent")
    assert commons.session.verify is True
    assert archive.session.verify is True


def test_commons_accepts_cc_by_and_cc_by_sa():
    assert assess_license("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")[0]
    assert assess_license("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/")[0]
