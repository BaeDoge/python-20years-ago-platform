from __future__ import annotations

import csv
import json
import io
from pathlib import Path
from typing import Any

from ..categories import normalize_category
from ..dates import normalize_date
from ..utils import clean_text, fingerprint, json_text

FIELD_ALIASES = {
    "title": ["title", "제목", "뉴스제목", "기사제목"],
    "published_at": ["published_at", "일자", "등록일", "작성일", "게시일", "발행일"],
    "event_date": ["event_date", "발생일", "사건일", "방송일", "경기일", "행사일"],
    "publisher": ["publisher", "언론사", "출처", "매체", "기관"],
    "summary": ["summary", "요약", "본문요약", "리드문", "설명"],
    "url": ["url", "원문url", "링크", "원문링크", "기사url"],
    "category": ["category", "분야", "카테고리"],
    "tags": ["tags", "키워드", "검색어", "태그"],
    "period_start": ["period_start", "기간시작", "시작일"],
    "period_end": ["period_end", "기간종료", "종료일"],
    "date_accuracy": ["date_accuracy", "날짜정확도", "날짜검증상태"],
    "verification_note": ["verification_note", "검증메모", "날짜검증메모"],
    "verification_source_url": ["verification_source_url", "검증출처", "날짜검증출처"],
}


def _find(row: dict[str, Any], aliases: list[str]) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for alias in aliases:
        if alias.lower() in lowered:
            return clean_text(lowered[alias.lower()])
    return ""


def import_csv(path: Path, default_category: str = "history") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    # utf-8-sig handles common exports; decode the entire file before selecting a fallback.
    raw_bytes = path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp949")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    for row in reader:
        title = _find(row, FIELD_ALIASES["title"])
        if not title:
            continue
        published_at = normalize_date(_find(row, FIELD_ALIASES["published_at"]))
        event_date = normalize_date(_find(row, FIELD_ALIASES["event_date"]))
        period_start = normalize_date(_find(row, FIELD_ALIASES["period_start"]))
        period_end = normalize_date(_find(row, FIELD_ALIASES["period_end"]))
        # Imported verification labels are not trusted automatically. A reviewer must
        # check the cited evidence and use the verify-record command explicitly.
        if event_date or period_start or period_end:
            accuracy = "PENDING"
        else:
            accuracy = "UNKNOWN"
        category = normalize_category(_find(row, FIELD_ALIASES["category"]), default_category)
        tags_raw = _find(row, FIELD_ALIASES["tags"])
        tags = [x.strip() for x in tags_raw.replace(";", ",").split(",") if x.strip()]
        source_url = _find(row, FIELD_ALIASES["url"])
        publisher = _find(row, FIELD_ALIASES["publisher"])
        summary = _find(row, FIELD_ALIASES["summary"])
        raw = {str(k): clean_text(v) for k, v in row.items() if k is not None}
        rows.append({
            "fingerprint": fingerprint(title, publisher, source_url),
            "category": category,
            "title": title,
            "summary": summary[:1200],
            "publisher": publisher,
            "source_name": "CSV_IMPORT",
            "source_url": source_url,
            "published_at": published_at,
            "event_date": event_date,
            "period_start": period_start,
            "period_end": period_end,
            "date_accuracy": accuracy,
            "verification_note": _find(row, FIELD_ALIASES["verification_note"]),
            "verification_source_url": _find(row, FIELD_ALIASES["verification_source_url"]),
            "tags_json": json_text(tags),
            "raw_json": json_text(raw),
        })
    return rows
