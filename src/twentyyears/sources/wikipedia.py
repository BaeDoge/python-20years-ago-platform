from __future__ import annotations

import calendar
import html
import json
import re
from datetime import date
from typing import Any

import requests

from ..network import source_timeout, ssl_verify
from ..utils import clean_text, fingerprint, json_text

API_URL = "https://en.wikipedia.org/w/api.php"

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}

# These are curated chronological/index pages, not broad keyword searches.
# Each page is inspected for dated entries matching the requested calendar day
# or a clearly bounded month-long period that contains that day.
CATEGORY_PAGES: dict[str, tuple[str, ...]] = {
    "history": (
        "December_4",
        "2006_in_South_Korea",
    ),
    "music": (
        "2006_in_South_Korean_music",
        "2006_in_music",
    ),
    "entertainment": (
        "List_of_South_Korean_films_of_2006",
        "2006_in_video_games",
    ),
    "sports": (
        "December_2006_in_sports",
        "2006_in_South_Korean_football",
        "2006_in_sports",
    ),
    "technology": (
        "2006_in_science",
    ),
    "lifestyle": (
        "2006_in_South_Korea",
        "2006_in_South_Korean_music",
        "2006_in_music",
    ),
}


def _strip_markup(value: str) -> str:
    text = html.unescape(value or "")
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"<ref\b[^>]*>.*?</ref\s*>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<ref\b[^>]*/\s*>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    # Resolve ordinary internal links and templates without evaluating page content.
    text = re.sub(r"\[\[(?:[^|\]]+\|)?([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[(?:https?://\S+)\s+([^\]]+)\]", r"\1", text)
    for _ in range(3):
        text = re.sub(r"\{\{[^{}]*\}\}", " ", text)
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"\[\d+\]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return clean_text(text).strip(" |;,:–—-")


def _month_number(value: str) -> int | None:
    return MONTHS.get(value.strip().lower())


def _parse_date(value: str, current_month: int | None, target_year: int) -> date | None:
    text = _strip_markup(value).strip().replace("–", "-").replace("—", "-")
    text = re.sub(r"\([^)]*\)", "", text).strip()
    # Prefer day-month-year before month-day so the day parser does not read
    # the first two digits of a trailing year (e.g. "4 December 2006" as Dec 20).
    candidates = [
        r"(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+(?P<year>\d{4}))?",
        r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(?P<year>\d{4}))?",
        r"(?P<year>\d{4})[-/](?P<num_month>\d{1,2})[-/](?P<day>\d{1,2})",
    ]
    for pattern in candidates:
        match = re.search(pattern, text, flags=re.I)
        if not match:
            continue
        groups = match.groupdict()
        year = int(groups.get("year") or target_year)
        if groups.get("num_month"):
            month = int(groups["num_month"])
        else:
            month = _month_number(groups["month"] or "")
        day = int(groups["day"])
        if year != target_year or month is None:
            return None
        try:
            return date(year, month, day)
        except ValueError:
            return None

    # Month tables often contain only a day number in the first column.
    if current_month is not None and re.fullmatch(r"0?\d{1,2}", text):
        try:
            return date(target_year, current_month, int(text))
        except ValueError:
            return None
    return None


def _parse_period_range(value: str, target_year: int) -> tuple[date, date] | None:
    """Parse inclusive ranges such as '1–4 March' or 'March 1–4'."""
    text = _strip_markup(value).strip().replace("–", "-").replace("—", "-")
    patterns = (
        r"(?P<start>\d{1,2})\s*[-/]\s*(?P<end>\d{1,2})\s+(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+(?P<year>\d{4}))?",
        r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)\s+(?P<start>\d{1,2})\s*[-/]\s*(?P<end>\d{1,2})(?:,?\s*(?P<year>\d{4}))?",
    )
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if not match:
            continue
        values = match.groupdict()
        year = int(values.get("year") or target_year)
        month = _month_number(values["month"])
        if year != target_year or month is None:
            return None
        try:
            start = date(year, month, int(values["start"]))
            end = date(year, month, int(values["end"]))
        except ValueError:
            return None
        if end < start:
            return None
        return start, end
    return None


def _looks_like_event(summary: str, method: str) -> bool:
    """Discard outline labels while retaining factual sentences and results."""
    text = clean_text(summary)
    if len(text) < 22:
        return False
    if method == "month_period_bullet":
        return True
    if re.search(r"\d", text):
        return True
    if re.search(
        r"\b(?:is|was|were|becomes|became|announces|announced|opens|opened|dies|died|"
        r"wins|won|defeats|defeated|founded|released|launches|launched|appointed|"
        r"resigns|resigned|signs|signed|starts|started|ends|ended|survives|win|wins|won|happens|happened|occurred|occurs|"
        r"survived|suspends|suspended|completes|completed|sets|set)\b",
        text,
        flags=re.I,
    ):
        return True
    return len(text) >= 100


def _event_text(value: str) -> tuple[str, str]:
    text = _strip_markup(value)
    text = re.sub(r"^[*#;:|!\s]+", "", text)
    text = re.sub(r"^(?:19|20)\d{2}\s*[-–—:]?\s+", "", text)
    text = re.sub(
        r"^(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,?\s+\d{4})?\s*[-–—:]\s*",
        "",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"^\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?\s*[-–—:]\s*",
        "",
        text,
        flags=re.I,
    )
    text = clean_text(text)
    if not text:
        return "", ""
    # Prefer a concise title, but retain the complete sourced description.
    first = re.split(r"\s+[–—:]\s+|\.\s+", text, maxsplit=1)[0].strip()
    title = first[:100] if first else text[:100]
    if len(title) < 4:
        title = text[:100]
    return title, text[:1200]


def _page_records(
    wikitext: str,
    page_title: str,
    category: str,
    target_date: str,
) -> list[dict[str, Any]]:
    target = date.fromisoformat(target_date)
    year = target.year
    source_url = f"https://en.wikipedia.org/wiki/{page_title}"
    records: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add_record(
        title: str,
        summary: str,
        *,
        event_day: date | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
        method: str,
        original_line: str,
    ) -> None:
        title = clean_text(title)
        summary = clean_text(summary)
        if not title or len(title) < 3 or not summary:
            return
        if method in {"on_this_day", "dated_heading", "dated_bullet", "month_period_bullet"}:
            if not _looks_like_event(summary, method):
                return
        if event_day and event_day != target:
            return
        if period_start and period_end and not (period_start <= target <= period_end):
            return
        identity = f"{title.lower()}|{summary.lower()}"
        if identity in seen:
            return
        seen.add(identity)
        exact = event_day is not None
        records.append({
            "fingerprint": fingerprint("WIKIPEDIA", category, target_date, identity),
            "category": category,
            "title": title[:180],
            "summary": summary[:1200],
            "publisher": f"Wikipedia: {page_title.replace('_', ' ')}",
            "source_name": "WIKIPEDIA",
            "source_url": source_url,
            "published_at": None,
            "event_date": event_day.isoformat() if exact else None,
            "period_start": period_start.isoformat() if period_start else None,
            "period_end": period_end.isoformat() if period_end else None,
            "date_accuracy": "PENDING",
            "verification_note": (
                "Wikipedia의 날짜별 항목에서 추출한 후보. LLM 두 모델의 날짜 분류 및 근거 검토 전 상태."
            ),
            "verification_source_url": source_url,
            "tags_json": json_text(["Wikipedia", "chronology", method]),
            "raw_json": json_text({
                "page_title": page_title,
                "extract_method": method,
                "original_line": original_line[:1500],
                "date_scope": "EXACT" if exact else "MONTH",
            }),
        })

    lines = wikitext.splitlines()
    current_month: int | None = None
    table_rows: list[str] = []
    in_table = False
    current_exact_section = False
    section_lines: list[str] = []

    def flush_table_row(row_lines: list[str], month_context: int | None) -> None:
        if not row_lines:
            return
        cells: list[str] = []
        for row_line in row_lines:
            line = row_line.strip()
            if not line or line.startswith(("|-", "|}", "{|")):
                continue
            if line.startswith(("|", "!")):
                payload = line[1:].strip()
                split_cells = re.split(r"\s*!!?\s*|\s*\|\|\s*", payload)
                cells.extend(cell.strip() for cell in split_cells if cell.strip())
        if len(cells) < 2:
            return
        parsed_day: date | None = None
        date_cell_index: int | None = None
        for idx, cell in enumerate(cells[:5]):
            parsed = _parse_date(cell, month_context, year)
            if parsed == target:
                parsed_day = parsed
                date_cell_index = idx
                break
        if not parsed_day or date_cell_index is None:
            return
        content_cells = [
            _strip_markup(cell) for idx, cell in enumerate(cells) if idx != date_cell_index
        ]
        content_cells = [cell for cell in content_cells if cell and len(cell) > 1]
        if not content_cells:
            return
        title = content_cells[0]
        summary = " | ".join(content_cells[:5])
        add_record(
            title,
            summary,
            event_day=parsed_day,
            method="dated_wikitable_row",
            original_line=" || ".join(row_lines),
        )

    # First pass: date headings and structured wikitables.
    for line in lines:
        heading = re.match(r"^\s*={2,6}\s*(.*?)\s*={2,6}\s*$", line)
        if heading:
            if current_exact_section and section_lines:
                for section_line in section_lines:
                    stripped = section_line.strip()
                    if stripped.startswith(("*", "#")):
                        title, summary = _event_text(stripped)
                        add_record(title, summary, event_day=target, method="dated_heading", original_line=stripped)
            current_exact_section = False
            section_lines = []
            heading_text = _strip_markup(heading.group(1))
            month_match = next((name for name in MONTHS if name.lower() in heading_text.lower()), None)
            if month_match:
                current_month = MONTHS[month_match]
            heading_date = _parse_date(heading_text, current_month, year)
            if heading_date == target:
                current_exact_section = True
            continue

        if re.match(r"^\s*\{\|", line):
            in_table = True
            table_rows = []
            continue
        if in_table and line.strip().startswith("|}"):
            flush_table_row(table_rows, current_month)
            table_rows = []
            in_table = False
            continue
        if in_table:
            if line.strip().startswith("|-"):
                flush_table_row(table_rows, current_month)
                table_rows = []
            else:
                table_rows.append(line)
            continue
        if current_exact_section:
            section_lines.append(line)

    if current_exact_section and section_lines:
        for section_line in section_lines:
            stripped = section_line.strip()
            if stripped.startswith(("*", "#")):
                title, summary = _event_text(stripped)
                add_record(title, summary, event_day=target, method="dated_heading", original_line=stripped)

    # Second pass: on-this-day and directly dated bullet entries.
    # December_4-style pages use the year as the first token.
    is_day_page = bool(re.fullmatch(r"[A-Z][a-z]+_\d{1,2}", page_title))
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith(("*", "#")):
            continue
        if is_day_page:
            year_match = re.match(r"^[*#]+\s*(\d{4})\s*[-–—:]\s*(.+)$", stripped)
            if year_match and int(year_match.group(1)) == year:
                title, summary = _event_text(year_match.group(2))
                add_record(title, summary, event_day=target, method="on_this_day", original_line=stripped)
                continue

        match = re.match(
            r"^[*#]+\s*((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,?\s+\d{4})?|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?)\s*[-–—:]\s*(.+)$",
            stripped,
            flags=re.I,
        )
        if match and _parse_date(match.group(1), current_month, year) == target:
            title, summary = _event_text(match.group(2))
            add_record(title, summary, event_day=target, method="dated_bullet", original_line=stripped)
            continue

        # Country-year pages also contain date ranges such as "1-4 March".
        range_match = re.match(
            r"^[*#]+\s*((?:\d{1,2}\s*[-–—/]\s*\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}\s*[-–—/]\s*\d{1,2}(?:,?\s*\d{4})?))\s*[:–—-]\s*(.+)$",
            stripped,
            flags=re.I,
        )
        if range_match:
            date_range = _parse_period_range(range_match.group(1), year)
            if date_range and date_range[0] <= target <= date_range[1]:
                title, summary = _event_text(range_match.group(2))
                add_record(
                    title,
                    summary,
                    period_start=date_range[0],
                    period_end=date_range[1],
                    method="month_period_bullet",
                    original_line=stripped,
                )
            continue

        # Country-year summaries commonly contain month-only bullet events.
        month_match = re.match(
            r"^[*#]+\s*(January|February|March|April|May|June|July|August|September|October|November|December)\s*[-–—:]\s*(.+)$",
            stripped,
            flags=re.I,
        )
        if month_match and MONTHS[month_match.group(1).lower()] == target.month:
            month = target.month
            last_day = calendar.monthrange(year, month)[1]
            title, summary = _event_text(month_match.group(2))
            add_record(
                title,
                summary,
                period_start=date(year, month, 1),
                period_end=date(year, month, last_day),
                method="month_period_bullet",
                original_line=stripped,
            )

    return records


class WikipediaCollector:
    """Find dated events/releases in curated Wikipedia chronology pages."""

    def __init__(self, user_agent: str):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.session.verify = ssl_verify()

    def search(self, target_date: str, category: str, limit: int = 40) -> list[dict[str, Any]]:
        if category not in CATEGORY_PAGES:
            raise ValueError(f"Unsupported Wikipedia category: {category}")
        date.fromisoformat(target_date)
        pages = CATEGORY_PAGES[category]
        params = {
            "action": "query",
            "prop": "revisions",
            "titles": "|".join(pages),
            "rvprop": "content",
            "rvslots": "main",
            "format": "json",
            "formatversion": 2,
        }
        response = self.session.get(API_URL, params=params, timeout=source_timeout())
        response.raise_for_status()
        payload = response.json()
        page_data = payload.get("query", {}).get("pages", [])
        results: list[dict[str, Any]] = []
        for page in page_data:
            if page.get("missing"):
                continue
            title = str(page.get("title") or "").replace(" ", "_")
            revisions = page.get("revisions") or []
            if not revisions:
                continue
            revision = revisions[0]
            slots = revision.get("slots") or {}
            main = slots.get("main") or {}
            wikitext = main.get("content") or revision.get("content") or ""
            if not wikitext:
                continue
            results.extend(_page_records(wikitext, title, category, target_date))
        # Stable deduplication and a bounded result set per category.
        unique: dict[str, dict[str, Any]] = {}
        for item in results:
            unique.setdefault(item["fingerprint"], item)
        return list(unique.values())[:max(1, min(limit, 100))]
