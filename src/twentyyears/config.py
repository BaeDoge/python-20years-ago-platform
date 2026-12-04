from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

@dataclass(frozen=True)
class Settings:
    data_dir: Path
    db_path: Path
    omniroute_api_key: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_seconds: int
    review_llm_base_url: str
    review_llm_api_key: str
    review_llm_model: str
    review_llm_timeout_seconds: int
    font_path: str
    commons_user_agent: str


def get_settings() -> Settings:
    data_dir = Path(os.getenv("DATA_DIR", str(ROOT_DIR / "data"))).expanduser()
    if not data_dir.is_absolute():
        data_dir = (ROOT_DIR / data_dir).resolve()
    db_value = Path(os.getenv("DB_PATH", str(data_dir / "20years.db"))).expanduser()
    if not db_value.is_absolute():
        db_value = (ROOT_DIR / db_value).resolve()
    writer_api_key = os.getenv("LLM_API_KEY", "")
    reviewer_api_key = os.getenv("REVIEW_LLM_API_KEY", "")
    shared_api_key = os.getenv("OMNIROUTE_API_KEY", "") or writer_api_key or reviewer_api_key
    return Settings(
        data_dir=data_dir,
        omniroute_api_key=shared_api_key,
        db_path=db_value,
        llm_base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:20128/v1").rstrip("/"),
        llm_api_key=writer_api_key or shared_api_key,
        llm_model=os.getenv("LLM_MODEL", "auto"),
        llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
        review_llm_base_url=os.getenv("REVIEW_LLM_BASE_URL", os.getenv("LLM_BASE_URL", "http://127.0.0.1:20128/v1")).rstrip("/"),
        review_llm_api_key=reviewer_api_key or shared_api_key,
        review_llm_model=os.getenv("REVIEW_LLM_MODEL", "local-model"),
        review_llm_timeout_seconds=int(os.getenv("REVIEW_LLM_TIMEOUT_SECONDS", "240")),
        font_path=os.getenv("FONT_PATH", r"C:\Windows\Fonts\malgun.ttf"),
        commons_user_agent=os.getenv(
            "COMMONS_USER_AGENT",
            "20years-ago/0.4 (https://github.com/BaeDoge/python-20years-ago-platform/issues)",
        ),
    )
