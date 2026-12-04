import pytest
import truststore

from twentyyears.network import (
    enable_system_cert_store,
    image_timeout,
    internet_archive_enabled,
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
    import twentyyears.network as network

    monkeypatch.setattr(network, "_INSECURE_SSL_WARNING_EMITTED", False)
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")
    with pytest.warns(RuntimeWarning, match="TLS server certificates and hostnames are NOT verified"):
        assert ssl_verify() is False
    assert network._INSECURE_SSL_WARNING_EMITTED is True


def test_insecure_ssl_warning_is_not_repeated_for_each_collector(monkeypatch):
    import warnings
    import twentyyears.network as network

    monkeypatch.setattr(network, "_INSECURE_SSL_WARNING_EMITTED", False)
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")
    with pytest.warns(RuntimeWarning):
        CommonsCollector("test-agent")
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        InternetArchiveCollector("test-agent")
    assert not captured


def test_invalid_ssl_verification_value_fails_closed(monkeypatch):
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "maybe")
    with pytest.warns(RuntimeWarning, match="certificate verification remains enabled"):
        assert ssl_verify() is True


def test_collectors_apply_ssl_verification_setting(monkeypatch):
    import twentyyears.network as network

    monkeypatch.setattr(network, "_INSECURE_SSL_WARNING_EMITTED", True)
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")
    commons = CommonsCollector("test-agent")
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



def test_internet_archive_can_be_disabled_for_restricted_networks(monkeypatch):
    monkeypatch.delenv("ENABLE_INTERNET_ARCHIVE", raising=False)
    assert internet_archive_enabled() is True

    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")
    assert internet_archive_enabled() is False


def test_commons_download_retries_with_referer_and_original_url(tmp_path, monkeypatch):
    import json
    import requests

    class FakeResponse:
        def __init__(self, status_code, content_type="image/jpeg"):
            self.status_code = status_code
            self.headers = {"Content-Type": content_type}
            self.closed = False

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError("403 Forbidden", response=self)

        def iter_content(self, chunk_size):
            yield b"image-data"

        def close(self):
            self.closed = True

    class FakeSession:
        def __init__(self):
            self.headers = {}
            self.verify = False
            self.calls = []
            self.responses = [FakeResponse(403), FakeResponse(200)]

        def get(self, url, **kwargs):
            self.calls.append((url, kwargs))
            return self.responses.pop(0)

    collector = CommonsCollector("20years-ago-test/1.0")
    session = FakeSession()
    collector.session = session
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "false")

    asset = {
        "id": 17,
        "license_allowed": 1,
        "image_url": "https://upload.wikimedia.org/thumb.jpg?utm_source=commons.wikimedia.org",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:Sample.jpg",
        "raw_json": json.dumps({
            "original_url": "https://upload.wikimedia.org/original.jpg?utm_campaign=commons",
        }),
    }

    output = collector.download(asset, tmp_path)

    assert output.read_bytes() == b"image-data"
    assert len(session.calls) == 2
    assert session.calls[0][1]["headers"]["Referer"] == asset["source_page_url"]
    assert session.calls[0][1]["timeout"] == image_timeout()
    assert session.calls[1][0] == "https://upload.wikimedia.org/original.jpg"


def test_commons_download_reports_all_403_fallbacks(tmp_path):
    import json
    import requests

    class FakeResponse:
        status_code = 403
        headers = {"Content-Type": "text/html"}

        def raise_for_status(self):
            raise requests.HTTPError("403 Forbidden", response=self)

        def close(self):
            pass

    class FakeSession:
        headers = {}
        verify = False

        def get(self, url, **kwargs):
            return FakeResponse()

    collector = CommonsCollector("20years-ago-test/1.0")
    collector.session = FakeSession()
    asset = {
        "id": 18,
        "license_allowed": 1,
        "image_url": "https://upload.wikimedia.org/blocked.jpg",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:Blocked.jpg",
        "raw_json": json.dumps({"original_url": "https://upload.wikimedia.org/blocked-original.jpg"}),
    }

    with pytest.raises(RuntimeError, match="모두 다운로드를 거부했습니다"):
        collector.download(asset, tmp_path)
