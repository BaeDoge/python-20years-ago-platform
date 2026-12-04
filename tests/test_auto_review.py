from twentyyears.editorial import classify_pending_records


class FakeLLM:
    def __init__(self, payload):
        self.payload = payload

    def chat_json(self, system_prompt, user_payload):
        return self.payload


def test_batch_classifier_keeps_only_known_ids_and_valid_decisions():
    records = [
        {"id": 7, "title": "2006년 12월 4일 발표", "summary": "요약", "event_date": "2006-12-04"},
    ]
    client = FakeLLM({
        "items": [
            {"id": 7, "date_accuracy": "YEAR_ONLY", "reason": "연도 범위만 확인"},
            {"id": 99, "date_accuracy": "EXACT", "reason": "unknown id"},
            {"id": 7, "date_accuracy": "INVALID", "reason": "invalid decision"},
        ]
    })

    result = classify_pending_records(client, "2006-12-04", "history", records)

    assert result == {7: {"id": 7, "date_accuracy": "YEAR_ONLY", "reason": "연도 범위만 확인"}}
