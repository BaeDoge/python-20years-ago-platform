from __future__ import annotations

from typing import Any
from urllib.parse import quote

import requests

from ..dates import normalize_date
from ..network import source_timeout, ssl_verify
from ..utils import clean_text, fingerprint, json_text

API_URL = "https://archive.org/advancedsearch.php"


def _as_text(value: Any) -> str:
    if isinstance(value, list):
        return "; ".join(clean_text(x) for x in value if clean_text(x))
    return clean_text(value)


class InternetArchiveCollector:
    """Searches archive item metadata; metadata dates are never auto-verified as event dates."""

    def __init__(self, user_agent: str):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.session.verify = ssl_verify()

    def search(self, query: str, year: int | None = None, rows: int = 50, category: str = "history") -> list[dict[str, Any]]:
        lucene_query = f"({query})"
        if year:
            lucene_query += f" AND year:{int(year)}"
        params = {
            "q": lucene_query,
            "fl[]": ["identifier", "title", "creator", "date", "year", "description", "subject", "mediatype", "licenseurl", "publicdate"],
            "rows": min(max(int(rows), 1), 100),
            "page": 1,
            "output": "json",
            "sort[]": "publicdate desc",
        }
        response = self.session.get(API_URL, params=params, timeout=source_timeout())
        response.raise_for_status()
        payload = response.json()
        docs = payload.get("response", {}).get("docs", [])
        items: list[dict[str, Any]] = []
        for doc in docs:
            identifier = clean_text(doc.get("identifier"))
            title = clean_text(doc.get("title"))
            if not identifier or not title:
                continue
            raw_date = _as_text(doc.get("date"))
            exact_date = normalize_date(raw_date)
            description = _as_text(doc.get("description"))[:1200]
            subjects = doc.get("subject", [])
            if isinstance(subjects, str):
                subjects = [subjects]
            detail_url = f"https://archive.org/details/{quote(identifier)}"
            publicdate = normalize_date(_as_text(doc.get("publicdate")))
            items.append({
                "fingerprint": fingerprint("INTERNET_ARCHIVE", identifier),
                "category": category,
                "title": title,
                "summary": description,
                "publisher": _as_text(doc.get("creator")) or "Internet Archive item metadata",
                "source_name": "INTERNET_ARCHIVE",
                "source_url": detail_url,
                "published_at": publicdate,
                "event_date": exact_date,
                "period_start": None,
                "period_end": None,
                "date_accuracy": "PENDING" if exact_date else "UNKNOWN",
                "verification_note": "Internet Archive item metadata date; actual event/publication date requires independent verification.",
                "verification_source_url": detail_url,
                "tags_json": json_text(subjects),
                "raw_json": json_text({**doc, "mediatype": doc.get("mediatype"), "licenseurl": doc.get("licenseurl")}),
            })
        return items
