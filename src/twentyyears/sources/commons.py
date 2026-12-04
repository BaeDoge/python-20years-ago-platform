from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from ..network import image_timeout, source_timeout, ssl_verify
from ..utils import clean_text, fingerprint, json_text

API_URL = "https://commons.wikimedia.org/w/api.php"


def _meta(ext: dict[str, Any], key: str) -> str:
    value = ext.get(key, {}) if isinstance(ext, dict) else {}
    if isinstance(value, dict):
        value = value.get("value", "")
    return clean_text(value)


def assess_license(short_name: str, license_url: str) -> tuple[bool, str]:
    text = f"{short_name} {license_url}".lower()
    if not text.strip():
        return False, "라이선스 메타데이터 없음"
    if any(x in text for x in ["noncommercial", "non-commercial", "by-nc", "-nc"]):
        return False, "비상업적 이용 제한(NC)"
    if any(x in text for x in ["no derivatives", "no-derivatives", "by-nd", "-nd"]):
        return False, "변경 금지(ND)"
    if "gfdl" in text or "gnu free documentation" in text:
        return False, "GFDL은 초기 기본 허용 목록에서 제외"
    if any(x in text for x in ["public domain", "cc0", "creativecommons.org/publicdomain/zero"]):
        return True, "퍼블릭 도메인 또는 CC0 후보(원본 조건 확인 필요)"
    if re.search(r"cc by(?:-sa)?(?:\s|[-/]?\d|$)", short_name.lower()) or "creativecommons.org/licenses/by/" in text or "creativecommons.org/licenses/by-sa/" in text:
        return True, "CC BY/CC BY-SA 후보(저작자 표시 및 라이선스 조건 준수 필요)"
    return False, "초기 자동 허용 라이선스 목록에 없음"


def _clean_download_url(url: str) -> str:
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_")]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _download_candidates(asset: dict[str, Any]) -> list[str]:
    raw: dict[str, Any] = {}
    try:
        value = asset.get("raw_json")
        raw = json.loads(value) if isinstance(value, str) else (value or {})
    except (TypeError, ValueError):
        raw = {}

    candidates = [
        asset.get("image_url"),
        raw.get("thumburl"),
        raw.get("original_url"),
    ]
    urls: list[str] = []
    for value in candidates:
        if not isinstance(value, str) or not value.startswith("https://"):
            continue
        cleaned = _clean_download_url(value)
        if cleaned not in urls:
            urls.append(cleaned)
    return urls


class CommonsCollector:
    def __init__(self, user_agent: str):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.session.verify = ssl_verify()

    def search(\n        self, query: str, limit: int = 20, category: str = "unknown",\n        related_record_id: int | None = None,\n    ) -> list[dict[str, Any]]:
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6,
            "gsrlimit": min(max(limit, 1), 50),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|metadata",
            "iiurlwidth": 1600,
            "format": "json",
            "formatversion": 2,
        }
        response = self.session.get(API_URL, params=params, timeout=source_timeout())
        response.raise_for_status()
        payload = response.json()
        pages = payload.get("query", {}).get("pages", [])
        if isinstance(pages, dict):
            pages = list(pages.values())
        results = []
        for page in pages:
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            ext = info.get("extmetadata", {})
            license_short = _meta(ext, "LicenseShortName")
            license_url = _meta(ext, "LicenseUrl")
            allowed, reason = assess_license(license_short, license_url)
            image_url = info.get("thumburl") or info.get("url")
            original_url = info.get("url")
            if not image_url or not original_url:
                continue
            source_page_url = info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{page.get('title','').replace(' ', '_')}"
            artist = _meta(ext, "Artist")
            credit = _meta(ext, "Credit")
            description = _meta(ext, "ImageDescription")
            # Use only EXIF DateTimeOriginal as a capture-date candidate.
            # Generic DateTime can be a file-modification/export timestamp.
            image_taken_at = _meta(ext, "DateTimeOriginal")
            if not image_taken_at:
                for meta_item in info.get("metadata", []) or []:
                    if meta_item.get("name") == "DateTimeOriginal":
                        image_taken_at = clean_text(meta_item.get("value"))
                        if image_taken_at:
                            break
            # Raw EXIF metadata is kept for inspection; it is not proof that the photo depicts the target event.
            title = clean_text(page.get("title", "")).removeprefix("File:")
            results.append({
                "fingerprint": fingerprint("WIKIMEDIA_COMMONS", page.get("title", ""), original_url, related_record_id or ""),
                "title": title or "Untitled Commons image",
                "description": description[:800],
                "source_name": "WIKIMEDIA_COMMONS",
                "category": category,
                "related_record_id": related_record_id,
                "source_page_url": source_page_url,
                "image_url": image_url,
                "local_path": None,
                "artist": artist,
                "credit": credit,
                "license_short": license_short,
                "license_url": license_url,
                "license_allowed": 1 if allowed else 0,
                "license_reason": reason,
                "approved_for_use": 0,
                "review_note": None,
                "image_taken_at": image_taken_at,
                "image_date_status": "UNVERIFIED",
                "downloaded_at": None,
                "raw_json": json_text({
                    "title": page.get("title"),
                    "query": query,
                    "category": category,
                    "related_record_id": related_record_id,
                    "thumburl": info.get("thumburl"),
                    "original_url": original_url,
                    "extmetadata": ext,
                }),
            })
        return results

    def download(self, asset: dict[str, Any], destination_dir: Path) -> Path:
        if not asset.get("license_allowed"):
            raise ValueError("라이선스 메타데이터가 자동 허용 대상으로 확인되지 않아 다운로드하지 않습니다.")

        urls = _download_candidates(asset)
        if not urls:
            raise ValueError("다운로드할 HTTPS 이미지 URL이 없습니다.")

        destination_dir.mkdir(parents=True, exist_ok=True)
        referer = str(asset.get("source_page_url") or "https://commons.wikimedia.org/")
        last_error: Exception | None = None

        for url in urls:
            response = None
            try:
                response = self.session.get(
                    url,
                    headers={"Referer": referer},
                    timeout=image_timeout(),
                    stream=True,
                )
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").lower()
                if not content_type.startswith("image/"):
                    raise ValueError(f"이미지 응답이 아닙니다: {content_type}")

                suffix = ".jpg"
                if "png" in content_type:
                    suffix = ".png"
                elif "webp" in content_type:
                    suffix = ".webp"
                elif "gif" in content_type:
                    suffix = ".gif"

                digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
                asset_id = asset.get("id", "new")
                path = destination_dir / f"commons_{asset_id}_{digest}{suffix}"
                temporary_path = path.with_suffix(path.suffix + ".part")
                total = 0
                try:
                    with temporary_path.open("wb") as fp:
                        for chunk in response.iter_content(1024 * 128):
                            if not chunk:
                                continue
                            total += len(chunk)
                            if total > 25 * 1024 * 1024:
                                raise ValueError("이미지 파일이 25MB 제한을 초과했습니다.")
                            fp.write(chunk)
                    temporary_path.replace(path)
                except Exception:
                    temporary_path.unlink(missing_ok=True)
                    raise
                return path
            except requests.HTTPError as exc:
                last_error = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status not in {403, 404, 429}:
                    raise
            finally:
                if response is not None:
                    response.close()

        raise RuntimeError(
            f"Commons 이미지 URL {len(urls)}개가 모두 다운로드를 거부했습니다. "
            f"Referer를 포함해 썸네일/원본 URL을 재시도했지만 마지막 오류는 {last_error}"
        ) from last_error
