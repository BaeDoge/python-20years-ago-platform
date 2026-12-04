from __future__ import annotations

import hashlib
import html
import json
import re
import unicodedata
from typing import Any


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fingerprint(*parts: str) -> str:
    normalized = "|".join(unicodedata.normalize("NFKC", p or "").lower().strip() for p in parts)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def parse_json_response(text: str) -> dict:
    value = text.strip()
    if value.startswith("```"):
        value = re.sub(r"^```(?:json)?\s*", "", value)
        value = re.sub(r"\s*```$", "", value)
    start, end = value.find("{"), value.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM 응답에서 JSON 객체를 찾지 못했습니다.")
    data = json.loads(value[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("LLM 응답 최상위 값은 JSON 객체여야 합니다.")
    return data
