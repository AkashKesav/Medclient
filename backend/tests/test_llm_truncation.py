from app.services.llm_service import LLMService, take_truncated


def test_detects_finish_reason_length():
    assert LLMService._is_truncated({"choices": [{"finish_reason": "length"}]}) is True


def test_stop_is_not_truncated():
    assert LLMService._is_truncated({"choices": [{"finish_reason": "stop"}]}) is False


def test_malformed_payload_is_not_truncated():
    assert LLMService._is_truncated({}) is False
    assert LLMService._is_truncated({"choices": []}) is False


def test_take_truncated_clears_after_read():
    from app.services import llm_service as mod

    mod._last_truncated = True
    assert take_truncated() is True
    assert take_truncated() is False
