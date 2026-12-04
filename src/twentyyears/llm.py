from __future__ import annotations

import json
from typing import Any

import requests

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

    @staticmethod
    def _content_text(content: Any) -> str:
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            return "\n".join(
                str(item.get("text", "")).strip()
                for item in content
                if isinstance(item, dict) and item.get("text")
            ).strip()
        return ""

    def probe_chat(self) -> dict[str, Any]:
        """Check that the configured model returns usable assistant content."""
        response = self.session.post(
            f"{self.base_url}/chat/completions",
            json={
                "model": self.model,
                "temperature": 0,
                "max_tokens": 128,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are checking an API connection. Reply with exactly OK and nothing else.",
                    },
                    {"role": "user", "content": "Reply exactly OK."},
                ],
            },
            timeout=min(self.timeout, 60),
        )
        response.raise_for_status()
        payload = response.json()
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise RuntimeError(f"추론 API 응답에 choices가 없습니다: {payload}")

        choice = choices[0] if isinstance(choices[0], dict) else {}
        message = choice.get("message") or {}
        content = self._content_text(message.get("content"))
        if not content:
            finish_reason = choice.get("finish_reason")
            message_keys = ", ".join(sorted(message.keys())) if isinstance(message, dict) else "none"
            raise RuntimeError(
                "HTTP 요청은 성공했지만 assistant content가 비어 있습니다. "
                f"finish_reason={finish_reason!r}, message_keys={message_keys}. "
                "Combo가 빈 응답을 반환하거나 reasoning만 출력했을 수 있습니다."
            )
        return payload

    def chat_json(self, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "temperature": 0.25,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
        }
        response = self.session.post(url, json=body, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"LLM 응답 형식이 예상과 다릅니다: {data}") from exc
        text = self._content_text(content)
        if not text:
            choice = (data.get("choices") or [{}])[0]
            raise RuntimeError(
                "LLM이 비어 있는 응답을 반환했습니다. "
                f"finish_reason={choice.get('finish_reason')!r}, response={data}"
            )
        return parse_json_response(text)
