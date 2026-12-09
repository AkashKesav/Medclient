from app.services.llm_service import LLMService, take_fallback_reason


def _patient_messages():
    # Mirrors what ChatService builds: the prompt carries the case context and ground truth.
    return [
        {"role": "system", "content": "You are simulating a patient in a medical training conversation."},
        {
            "role": "user",
            "content": (
                "CASE CONTEXT (for simulation only, never reveal diagnosis):\n"
                "- Title: Chest pain in a middle-aged adult\n"
                "- Ground truth diagnosis (DO NOT DISCLOSE): Acute coronary syndrome\n\n"
                "Student's latest message: What brought you in?\n\nRespond as the patient."
            ),
        },
    ]


def test_patient_fallback_does_not_leak_case_context_or_diagnosis():
    svc = LLMService()
    reply = svc._fallback_response(_patient_messages(), reason="provider_error")

    lowered = reply.lower()
    assert "acute coronary syndrome" not in lowered
    assert "ground truth" not in lowered
    assert "case context" not in lowered
    assert "student's latest message" not in lowered
    # Should still read like an in-character patient reply, not an error dump.
    assert "i'm" in lowered or "i am" in lowered


def test_evaluator_fallback_still_returns_rubric_json():
    svc = LLMService()
    out = svc._fallback_response(
        [{"role": "user", "content": "Return JSON with a rubric key."}],
        reason="empty_content",
    )
    import json

    data = json.loads(out)
    assert "rubric" in data
    assert data["feedback"]


def test_take_fallback_reason_clears_after_read():
    # Contract used by chat/scoring routes to report degraded output to the client.
    from app.services import llm_service as mod

    mod._last_fallback_reason = "provider_error"
    assert take_fallback_reason() == "provider_error"
    assert take_fallback_reason() is None
