from types import SimpleNamespace

from twentyyears import source_diagnostics


class FakeResponse:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return {"query": {"general": {"sitename": "Wikipedia"}}}


def test_diagnostics_checks_wikipedia_and_commons_when_archive_disabled(monkeypatch, capsys):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "false")
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "true")
    requests_seen = []

    def fake_get(url, **kwargs):
        requests_seen.append(url)
        return FakeResponse()

    monkeypatch.setattr(source_diagnostics, "get_settings", lambda: SimpleNamespace(commons_user_agent="test"))
    monkeypatch.setattr(source_diagnostics.requests, "get", fake_get)

    result = source_diagnostics.run_source_diagnostics()
    output = capsys.readouterr().out

    assert result is True
    assert "Wikipedia" in output
    assert "Wikimedia Commons" in output
    assert "Internet Archive: ENABLE_INTERNET_ARCHIVE=false 설정으로 진단 생략" in output
    assert len(requests_seen) == 2
    assert any("en.wikipedia.org" in url for url in requests_seen)
    assert any("commons.wikimedia.org" in url for url in requests_seen)
    assert not any("archive.org" in url for url in requests_seen)


def test_diagnostics_includes_archive_when_enabled(monkeypatch, capsys):
    monkeypatch.setenv("ENABLE_INTERNET_ARCHIVE", "true")
    monkeypatch.setenv("SOURCE_SSL_VERIFY", "true")
    requests_seen = []

    def fake_get(url, **kwargs):
        requests_seen.append(url)
        return FakeResponse()

    monkeypatch.setattr(source_diagnostics, "get_settings", lambda: SimpleNamespace(commons_user_agent="test"))
    monkeypatch.setattr(source_diagnostics.requests, "get", fake_get)

    result = source_diagnostics.run_source_diagnostics()
    output = capsys.readouterr().out

    assert result is True
    assert "3/3개 활성 외부 소스 연결 성공" in output
    assert len(requests_seen) == 3
    assert any("archive.org" in url for url in requests_seen)
