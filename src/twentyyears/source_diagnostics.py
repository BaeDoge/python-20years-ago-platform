from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests

from .config import get_settings
from .network import image_timeout, internet_archive_enabled, source_timeout, ssl_verify

ARCHIVE_URL = "https://archive.org/advancedsearch.php"
COMMONS_URL = "https://commons.wikimedia.org/w/api.php"


def _probe(url: str, params: dict[str, Any], user_agent: str, verify: bool) -> int:
    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": user_agent},
        timeout=(5, 8),
        verify=verify,
    )
    response.raise_for_status()
    response.json()
    return response.status_code


def _failure_hint(exc: Exception) -> str:
    if isinstance(exc, requests.exceptions.SSLError):
        return (
            "TLS 인증서 검증 실패입니다. SOURCE_SSL_VERIFY=false를 선택하거나 "
            "Windows 인증서 저장소/IT 제공 CA 번들을 확인하세요."
        )
    if isinstance(exc, requests.exceptions.ProxyError):
        return (
            "프록시 연결 또는 인증 실패입니다. HTTPS_PROXY/HTTP_PROXY 주소와 인증 정책을 확인하고 "
            "사내 IT 부서에 외부 HTTPS 프록시 사용 가능 여부를 문의하세요."
        )
    if isinstance(exc, requests.exceptions.ConnectTimeout):
        return (
            "서버와 TCP 연결이 성립하지 않았습니다. 프록시 설정(HTTPS_PROXY), 방화벽의 외부망 허용 목록, "
            "현재 네트워크의 해당 도메인 접근 정책을 확인하세요. SOURCE_SSL_VERIFY=false로는 "
            "TCP 연결 차단을 해결할 수 없습니다."
        )
    if isinstance(exc, requests.exceptions.ReadTimeout):
        return (
            "연결은 시작됐지만 서버 응답이 제한 시간 안에 오지 않았습니다. "
            "SOURCE_READ_TIMEOUT_SECONDS 조정 또는 해당 제공자의 일시 장애 여부를 확인하세요."
        )
    return "프록시, 방화벽, DNS 및 해당 제공자의 일시 장애 여부를 확인하세요."


def run_source_diagnostics() -> bool:
    """Check public metadata endpoints without writing anything to the database."""
    settings = get_settings()
    ca_bundle = os.getenv("REQUESTS_CA_BUNDLE") or os.getenv("CURL_CA_BUNDLE")
    proxy_enabled = bool(
        os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")
        or os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
    )
    system_store = os.getenv("TWENTY_YEARS_USE_SYSTEM_CERT_STORE", "true").strip().lower() not in {
        "0", "false", "no", "off"
    }
    verify_enabled = ssl_verify()

    print("외부 자료 소스 연결 진단")
    print(f"- 시스템 인증서 저장소: {'사용' if system_store else '사용 안 함'}")
    print(f"- TLS 서버 인증서 검증: {'사용' if verify_enabled else '사용 안 함 (주의: HTTPS 가로채기 가능)'}")
    print(f"- CA 번들: {ca_bundle if ca_bundle else '별도 지정 없음'}")
    if ca_bundle and not Path(ca_bundle).expanduser().is_file():
        print("  경고: 지정한 CA 번들 파일 경로가 존재하지 않습니다.")
    print(f"- HTTPS 프록시 환경변수: {'설정됨' if proxy_enabled else '설정되지 않음'}")
    archive_status = "예" if internet_archive_enabled() else "아니요"
    print(f"- Internet Archive 사용: {archive_status}")
    print(f"- 자동 수집 타임아웃: 연결 {source_timeout()[0]}초 / 응답 {source_timeout()[1]}초")
    print(f"- 이미지 다운로드 타임아웃: 연결 {image_timeout()[0]}초 / 응답 {image_timeout()[1]}초")
    print("- API 호출은 결과를 저장하지 않는 연결 테스트입니다.")

    archive_enabled = internet_archive_enabled()
    if archive_enabled:
        checks = {
            "Internet Archive": (
                ARCHIVE_URL,
                {"q": "identifier:*", "rows": 0, "output": "json"},
            ),
            "Wikimedia Commons": (
                COMMONS_URL,
                {"action": "query", "meta": "siteinfo", "siprop": "general", "format": "json"},
            ),
        }
    else:
        print("- Internet Archive: ENABLE_INTERNET_ARCHIVE=false 설정으로 진단 생략")
        checks = {
            "Wikimedia Commons": (
                COMMONS_URL,
                {"action": "query", "meta": "siteinfo", "siprop": "general", "format": "json"},
            ),
        }
    results: dict[str, tuple[bool, str]] = {}
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(_probe, url, params, settings.commons_user_agent, verify_enabled): name
            for name, (url, params) in checks.items()
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                status = future.result()
                results[name] = (True, f"HTTP {status} / JSON 응답 확인")
            except Exception as exc:
                results[name] = (False, f"{type(exc).__name__}: {exc}")

    for name in checks:
        ok, detail = results[name]
        print(f"[{'성공' if ok else '실패'}] {name}: {detail}")
        if not ok:
            exc_text = detail.lower()
            if "ssl" in exc_text or "certificate" in exc_text:
                exc = requests.exceptions.SSLError(detail)
            elif "connecttimeout" in exc_text:
                exc = requests.exceptions.ConnectTimeout(detail)
            elif "readtimeout" in exc_text:
                exc = requests.exceptions.ReadTimeout(detail)
            elif "proxy" in exc_text:
                exc = requests.exceptions.ProxyError(detail)
            else:
                exc = RuntimeError(detail)
            print(f"  조치: {_failure_hint(exc)}")

    success_count = sum(1 for ok, _ in results.values() if ok)
    print(f"진단 결과: {success_count}/{len(checks)}개 활성 외부 소스 연결 성공")
    return success_count == len(checks)
