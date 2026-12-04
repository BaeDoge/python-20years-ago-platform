CATEGORIES = {
    "history": "역사·사건",
    "music": "음악",
    "entertainment": "방송·연예",
    "sports": "스포츠",
    "technology": "기술·IT",
    "lifestyle": "생활·트렌드",
}

ALIASES = {
    "역사": "history", "사건": "history", "역사·사건": "history",
    "음악": "music", "가요": "music", "음반": "music",
    "방송": "entertainment", "연예": "entertainment", "영화": "entertainment", "드라마": "entertainment",
    "스포츠": "sports", "야구": "sports", "축구": "sports",
    "기술": "technology", "it": "technology", "기술·it": "technology",
    "생활": "lifestyle", "트렌드": "lifestyle", "패션": "lifestyle",
}


def normalize_category(value: str | None, default: str = "history") -> str:
    if not value:
        return default
    key = value.strip().lower()
    if key in CATEGORIES:
        return key
    return ALIASES.get(key, default)
