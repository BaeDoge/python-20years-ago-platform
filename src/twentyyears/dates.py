from __future__ import annotations
from datetime import date
import re


def twenty_years_before(value: date) -> date:
    """Subtract 20 calendar years; map Feb 29 to Feb 28 when needed."""
    try:
        return value.replace(year=value.year - 20)
    except ValueError:
        return value.replace(year=value.year - 20, day=28)


def normalize_date(value: str | None) -> str | None:
    if not value:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    # Korean date notation and spreadsheet exports.
    raw = raw.replace("년", "-").replace("월", "-").replace("일", "")
    raw = raw.replace(".", "-").replace("/", "-")
    raw = re.sub(r"\s+", "", raw)
    # YYYYMMDD
    if len(raw) >= 8 and raw[:8].isdigit() and "-" not in raw[:8]:
        raw = f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
    # YYYY-M-D -> zero-padded date
    match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", raw)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
        except ValueError:
            return None
    raw = raw[:10]
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        return None
