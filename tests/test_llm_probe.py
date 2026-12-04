import pytest

from twentyyears.llm import LLMClient


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.request_kwargs = None

    def post(self, url, **kwargs):
        self.request_kwargs = {"url": url, **kwargs}
        return self.response


def make_client(payload):
    client = LLMClient.__new__(LLMClient)
    client.base_url = "http://localhost:20128/v1"
    client.model = "test-combo"
    client.timeout = 30
    client.session = FakeSession(FakeResponse(payload))
    return client


def test_probe_requires_non_empty_assistant_content():
    client = make_client({
        "choices": [{"message": {"content": None}, "finish_reason": "length"}]
    })

    with pytest.raises(RuntimeError, match="assistant content가 비어"):
        client.probe_chat()

    assert client.session.request_kwargs["json"]["max_tokens"] == 128


def test_probe_accepts_non_empty_assistant_content():
    client = make_client({
        "choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]
    })

    result = client.probe_chat()

    assert result["choices"][0]["message"]["content"] == "OK"
    assert client.session.request_kwargs["json"]["stream"] is False
