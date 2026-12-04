from __future__ import annotations

import json
from datetime import date
from typing import Any

from .categories import CATEGORIES
from .llm import LLMClient

SYSTEM_PROMPT = """너는 '20years-ago'의 역사 콘텐츠 편집자다.
목표는 정확히 20년 전 자료를 바탕으로 흥미롭고 향수를 자극하는 한국어 카드뉴스 초안을 만드는 것이다.

엄격한 규칙:
1. 제공된 source_records에 없는 사실, 인명, 수치, 순위, 날짜, 인용문을 만들어내지 않는다.
2. published_at(기사 게시일)을 event_date(실제 사건 발생일)로 간주하지 않는다.
3. date_accuracy가 EXACT인 자료만 '20년 전 오늘 실제로'라고 표현한다.
4. PERIOD는 '그 주/그 기간', YEAR_ONLY는 '2006년 당시'라고 범위를 밝혀 표현한다. UNKNOWN은 정확한 발생일을 확인하지 못했다고 명시하고 오늘의 사건으로 포장하지 않는다.
5. 각 슬라이드에는 사실을 뒷받침하는 evidence_record_ids를 반드시 넣는다. 근거가 없는 문장은 쓰지 않는다.
6. 선정된 소재가 대중적으로 흥미롭지 않거나 자료가 부족하면 억지로 채우지 말고 status='insufficient_evidence'를 반환한다.
7. 정치·사회 단신, 저관심 사건, 선정적 사고·범죄, 중복 소재는 추억형 콘텐츠로 부적합하면 제외한다.
8. 원문 기사의 문장을 길게 복제하지 않는다. 짧고 자연스러운 재서술로 작성한다.
9. 이미지 asset은 제공된 licensed_images 안에서만 선택하고 image_asset_id를 사용한다. 적절한 사진이 없으면 null로 둔다. 사진이 없다고 AI가 실제 사진을 대체하는 것처럼 표현하지 않는다.
10. related_record_id가 있는 이미지는 해당 record ID를 evidence_record_ids에 포함한 슬라이드에서만 사용한다. 관련 소재를 설명하는 참고 이미지로만 사용한다.
11. 촬영일이 UNVERIFIED이면 같은 날짜의 실제 현장 사진이라고 설명하지 않는다. 필요하면 image_caption에 '자료 이미지'라고 표시하고, 사진 제목/설명만으로 연도나 사건을 추정하지 않는다.

출력은 JSON 객체 하나만 반환한다. 스키마:
{
  "status": "ready|insufficient_evidence",
  "category": "category_code",
  "target_date": "YYYY-MM-DD",
  "title": "카드뉴스 전체 제목",
  "editorial_note": "날짜 범위와 자료 한계 설명",
  "slides": [
    {
      "slide_type": "cover|story|context|closing",
      "title": "짧은 제목",
      "body": "2~3개의 짧은 문장",
      "date_label": "정확한 날짜 또는 기간",
      "image_asset_id": null,
      "image_caption": "사진 설명 또는 빈 문자열",
      "evidence_record_ids": [1],
      "source_line": "출처명과 원문 링크를 간단히 표시"
    }
  ]
}
커버 포함 5~8장 이내로 구성한다. 각 카드 텍스트는 모바일에서 읽기 쉽게 간결하게 쓴다."""


def build_draft(client: LLMClient, target_date: str, category: str, records: list[dict[str, Any]], images: list[dict[str, Any]]) -> dict[str, Any]:
    payload = {
        "project": "20years-ago",
        "target_date": target_date,
        "comparison_year": int(target_date[:4]),
        "category": category,
        "category_label": CATEGORIES.get(category, category),
        "source_records": records,
        "licensed_images": [
            {k: img.get(k) for k in ["id", "title", "description", "source_page_url", "related_record_id", "artist", "license_short", "license_url", "local_path", "license_reason", "image_taken_at", "image_date_status"]}
            for img in images if img.get("license_allowed") and img.get("approved_for_use")
        ],
        "selection_instruction": "가능한 경우 이 카테고리에서 가장 흥미롭고 검증이 탄탄한 1~3개 소재를 선택하되, 빈약하면 status를 insufficient_evidence로 반환한다.",
    }
    result = client.chat_json(SYSTEM_PROMPT, payload)
    validate_draft(result, target_date, category, records, images)
    return result


def validate_draft(data: dict[str, Any], target_date: str, category: str,
                   records: list[dict[str, Any]], images: list[dict[str, Any]]) -> None:
    if data.get("target_date") != target_date:
        raise ValueError("LLM 초안의 target_date가 요청한 날짜와 다릅니다.")
    if data.get("category") != category:
        raise ValueError("LLM 초안의 category가 요청한 카테고리와 다릅니다.")
    status = data.get("status")
    if status not in {"ready", "insufficient_evidence"}:
        raise ValueError("LLM 초안의 status 값이 올바르지 않습니다.")
    slides = data.get("slides", [])
    if status == "ready" and not (5 <= len(slides) <= 8):
        raise ValueError("카드뉴스는 표지 포함 5~8장이어야 합니다.")
    if status == "ready" and not isinstance(slides, list):
        raise ValueError("slides는 배열이어야 합니다.")

    record_by_id = {int(record["id"]): record for record in records}
    image_by_id = {int(image["id"]): image for image in images}
    target_year = target_date[:4]

    for idx, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            raise ValueError(f"{idx}번 슬라이드 형식이 객체가 아닙니다.")
        if not slide.get("title") or not slide.get("body"):
            raise ValueError(f"{idx}번 슬라이드 제목 또는 본문이 비어 있습니다.")
        if len(str(slide.get("title", ""))) > 26 or len(str(slide.get("body", ""))) > 110:
            raise ValueError(f"{idx}번 슬라이드 텍스트가 카드뉴스 권장 분량을 초과했습니다.")

        used_ids = slide.get("evidence_record_ids", [])
        if not isinstance(used_ids, list) or not used_ids:
            raise ValueError(f"{idx}번 슬라이드에 근거 자료가 없습니다.")
        try:
            cited = [record_by_id[int(record_id)] for record_id in used_ids]
        except (ValueError, TypeError, KeyError):
            raise ValueError(f"{idx}번 슬라이드에 존재하지 않거나 잘못된 근거 record id가 있습니다.")

        scopes: set[str] = set()
        for record in cited:
            accuracy = record.get("date_accuracy")
            if accuracy == "EXACT":
                if record.get("event_date") != target_date:
                    raise ValueError(f"{idx}번 슬라이드의 EXACT 근거가 기준일 {target_date}과 일치하지 않습니다.")
                scopes.add("EXACT")
            elif accuracy == "PERIOD":
                start, end = record.get("period_start"), record.get("period_end")
                if not start or not end or not (start <= target_date <= end):
                    raise ValueError(f"{idx}번 슬라이드의 PERIOD 근거가 기준일을 포함하지 않습니다.")
                scopes.add("PERIOD")
            elif accuracy == "YEAR_ONLY":
                date_values = [record.get("event_date"), record.get("published_at")]
                if not any(value and str(value)[:4] == target_year for value in date_values):
                    raise ValueError(f"{idx}번 슬라이드의 YEAR_ONLY 근거가 기준 연도 {target_year}와 일치하지 않습니다.")
                scopes.add("YEAR_ONLY")
            else:
                raise ValueError(f"{idx}번 슬라이드에서 검증되지 않은 자료({accuracy})를 근거로 사용했습니다.")

        date_label = str(slide.get("date_label") or "")
        visible_copy = " ".join(str(slide.get(key) or "") for key in ("title", "body", "date_label"))
        if "YEAR_ONLY" in scopes:
            if f"{target_year}년" not in date_label:
                raise ValueError(f"{idx}번 슬라이드의 YEAR_ONLY 자료에는 date_label에 '{target_year}년'을 표시해야 합니다.")
            if "오늘" in visible_copy:
                raise ValueError(f"{idx}번 슬라이드의 YEAR_ONLY 자료를 '오늘'의 사건처럼 표현할 수 없습니다.")
        if "PERIOD" in scopes:
            if not date_label or not any(token in date_label for token in ("기간", "주간", "~", "부터", "까지")):
                raise ValueError(f"{idx}번 슬라이드의 PERIOD 자료에는 날짜 범위 또는 '주간/기간' 표기가 필요합니다.")
            if "오늘" in visible_copy:
                raise ValueError(f"{idx}번 슬라이드의 PERIOD 자료를 당일 사건처럼 표현할 수 없습니다.")

        image_id = slide.get("image_asset_id")
        if image_id is not None:
            try:
                image = image_by_id[int(image_id)]
            except (ValueError, TypeError, KeyError):
                raise ValueError(f"허용된 이미지 목록에 없는 image_asset_id: {image_id}")
            if not image.get("license_allowed") or not image.get("approved_for_use") or not image.get("local_path"):
                raise ValueError(f"{idx}번 슬라이드의 이미지는 라이선스·내용 검수 및 다운로드가 끝나지 않았습니다.")
            related_record_id = image.get("related_record_id")
            if related_record_id is not None and int(related_record_id) not in {int(value) for value in used_ids}:
                raise ValueError(f"{idx}번 슬라이드의 이미지는 연결된 원본 기록을 근거로 인용해야 합니다.")


REVIEW_PROMPT = """너는 20years-ago의 독립적인 사실 검수자다. 작성자와 다른 관점에서 원본 source_records와 draft를 대조하라.

검수 항목:
1. 사실 주장마다 evidence_record_ids가 실제 뒷받침하는지 확인한다. 근거가 없는 수치, 인물, 작품명, 순위, 날짜, 인용문은 critical이다.
2. published_at을 event_date로 오인하거나, PENDING/UNKNOWN 자료를 '오늘의 사건'으로 표현했는지 확인한다.
3. EXACT는 event_date가 target_date와 정확히 같은 자료에만 허용한다. PERIOD는 기간을 정확히 표기해야 한다.
4. 원문 기사 문장을 과도하게 복제하거나 출처를 임의로 만들어내지 않았는지 확인한다.
5. 저관심 단신, 선정적 소재, 중복 소재, 억지로 향수를 유도하는 표현을 지적한다.
6. 이미지가 licensed_images에 존재하는지, 승인된 이미지인지, related_record_id가 슬라이드의 evidence_record_ids에 포함되는지 확인한다. 촬영일이 UNVERIFIED이면 2006년 실제 현장 사진이라고 단정하지 않았는지 확인한다.
7. 자료가 부족하면 PASS하지 않는다.

반환은 JSON 객체 하나만: {
  "verdict": "pass|revise|reject",
  "summary": "검수 요약",
  "findings": [{"severity":"critical|warning|info","slide_no":1,"issue":"문제","evidence":"원본 자료의 어떤 부분과 불일치하는지"}],
  "date_check": "pass|fail|uncertain",
  "source_check": "pass|fail|uncertain",
  "image_check": "pass|fail|uncertain"
}
치명적 오류가 하나라도 있으면 verdict는 revise 또는 reject로 한다. 확실하지 않은 것은 pass로 추정하지 말고 uncertain으로 표시한다."""


def review_draft(client: LLMClient, target_date: str, category: str, records: list[dict[str, Any]], images: list[dict[str, Any]], draft: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "target_date": target_date,
        "category": category,
        "source_records": records,
        "licensed_images": [
            {k: img.get(k) for k in ["id", "title", "description", "source_page_url", "related_record_id", "artist", "license_short", "license_url", "approved_for_use", "image_taken_at", "image_date_status"]}
            for img in images if img.get("license_allowed") and img.get("approved_for_use")
        ],
        "draft": draft,
    }
    result = client.chat_json(REVIEW_PROMPT, payload)
    verdict = result.get("verdict")
    if verdict not in {"pass", "revise", "reject"}:
        raise ValueError("로컬 검수 결과 verdict가 올바르지 않습니다.")
    if not isinstance(result.get("findings", []), list):
        raise ValueError("로컬 검수 결과 findings는 배열이어야 합니다.")
    return result


RECORD_TRIAGE_PROMPT = """너는 20years-ago의 자료 날짜 분류 검수자다.
목표 날짜와 제공된 원본 메타데이터만 사용해 각 자료의 날짜 범위를 보수적으로 분류한다.
외부 URL을 실제로 열어 보았다고 주장하지 말고, 제공된 제목·요약·날짜 필드에 없는 사실을 추론하지 않는다.

규칙:
- EXACT: event_date가 target_date와 일치하고, 제목/요약이 실제 발생·방송·경기·발매 내용을 설명할 때만 선택한다. 게시일만 같은 것은 EXACT가 아니다.
- PERIOD: period_start와 period_end가 모두 있고 target_date를 포함할 때만 선택한다.
- YEAR_ONLY: event_date 또는 원본 자료의 명시적 대상 연도가 target_date의 연도와 일치하지만 정확한 하루는 확인할 수 없을 때 선택한다.
- UNKNOWN: 그 외, 자료 자체가 빈약하거나 연도조차 확인되지 않을 때 선택한다.
- source_url이 있어도 URL을 열어 확인한 것으로 간주하지 않는다.
- 판단이 애매하면 UNKNOWN으로 분류한다.

JSON만 반환:
{"items":[{"id":1,"date_accuracy":"EXACT|PERIOD|YEAR_ONLY|UNKNOWN","reason":"제공된 메타데이터만 근거로 한 짧은 사유"}]}
입력된 모든 ID를 정확히 한 번씩 반환한다."""


def classify_pending_records(client: LLMClient, target_date: str, category: str,
                             records: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Classify a batch of imported records using only their supplied metadata."""
    payload = {
        "target_date": target_date,
        "target_year": target_date[:4],
        "category": category,
        "records": [
            {key: record.get(key) for key in (
                "id", "title", "summary", "publisher", "source_name", "source_url",
                "published_at", "event_date", "period_start", "period_end", "raw_json"
            )}
            for record in records
        ],
    }
    result = client.chat_json(RECORD_TRIAGE_PROMPT, payload)
    items = result.get("items")
    if not isinstance(items, list):
        raise ValueError("일괄 날짜 검수 결과에 items 배열이 없습니다.")
    known_ids = {int(record["id"]) for record in records}
    decisions: dict[int, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            record_id = int(item.get("id"))
        except (TypeError, ValueError):
            continue
        decision = item.get("date_accuracy")
        if record_id not in known_ids or decision not in {"EXACT", "PERIOD", "YEAR_ONLY", "UNKNOWN"}:
            continue
        decisions[record_id] = item
    return decisions


REVISION_PROMPT = """너는 20years-ago의 카드뉴스 전문 편집자다.
독립 검수자의 지적을 반영해 기존 원고를 수정한다.
반드시 제공된 source_records만 근거로 사용하고, 새로운 사실·날짜·수치·인명·작품명을 추가하지 않는다.
검수자가 지적한 오류는 삭제하거나 근거에 맞게 바로잡는다. 근거가 불충분하면 해당 카드를 제거하거나 status를 insufficient_evidence로 바꾼다.
date_accuracy 규칙, 이미지 라이선스/촬영일 규칙, 카드 텍스트 길이, 5~8장 구조를 지킨다.
출력은 build_draft와 동일한 JSON 스키마만 반환한다. 마크다운 코드펜스나 해설을 붙이지 않는다."""


def revise_draft(client: LLMClient, target_date: str, category: str,
                 records: list[dict[str, Any]], images: list[dict[str, Any]],
                 draft: dict[str, Any], review_report: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "target_date": target_date,
        "category": category,
        "source_records": records,
        "licensed_images": [
            {key: image.get(key) for key in (
                "id", "title", "description", "source_page_url", "artist",
                "license_short", "license_url", "local_path", "related_record_id", "image_taken_at",
                "image_date_status"
            )}
            for image in images if image.get("license_allowed") and image.get("approved_for_use")
        ],
        "previous_draft": draft,
        "independent_review": review_report,
    }
    revised = client.chat_json(REVISION_PROMPT, payload)
    validate_draft(revised, target_date, category, records, images)
    return revised
