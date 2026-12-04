from __future__ import annotations

import requests
from typing import Any

from .config import Settings
from .utils import parse_json_response


class LLMClient:
    def __init__(self, settings: Settings, profile: str = "writer"):
        self.settings = settings
        if profile == "review":
            self.base_url = settings.review_llm_base_url
            self.api_key = settings.review_llm_api_key
            self.model = settings.review_llm_model
            self.timeout = settings.review_llm_timeout_seconds
        else:
            self.base_url = settings.llm_base_url
            self.api_key = settings.llm_api_key
            self.model = settings.llm_model
            self.timeout = settings.llm_timeout_seconds
        self.session = requests.Session()
        if self.api_key:
            self.session.headers["Authorization"] = f"Bearer {self.api_key}"
        self.session.headers["Content-Type"] = "application/json"

    def list_models(self) -> list[str]:
        response = self.session.get(f"{self.base_url}/models", timeout=20)
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data", [])
        return [str(item.get("id")) for item in data if isinstance(item, dict) and item.get("id")]

    def chat_json(self, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "temperature": 0.25,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": __import__("json").dumps(user_payload, ensure_ascii=False)},
            ],
        }
        response = self.session.post(url, json=body, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"LLM 응답 형식이 예상과 다릅니다: {data}") from exc
        if isinstance(content, list):
            content = "\n".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
        return parse_json_response(str(content))
