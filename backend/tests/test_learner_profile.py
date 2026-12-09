from app.services.memory_service import MemoryService


def _attempt(score, rubric=None, improvements=None, strengths=None):
    return {
        "kind": "attempt_outcome",
        "score": score,
        "rubric": {
            "rubric": rubric or {},
            "areas_for_improvement": improvements or [],
            "strengths": strengths or [],
        },
    }


def test_no_attempts_yields_neutral_guidance():
    text = MemoryService.build_learner_profile_text({"attempts": 0, "level": "unknown"})
    assert "No prior performance history" in text
    assert "neutral" in text.lower()


def test_struggling_learner_gets_less_forthcoming_guidance():
    profile = {"attempts": 3, "level": "struggling", "avg_total": 28.0, "weak_areas": [], "strengths": []}
    text = MemoryService.build_learner_profile_text(profile)
    assert "needs history-taking practice" in text
    assert "NOT volunteer" in text


def test_proficient_learner_gets_fuller_guidance():
    profile = {"attempts": 5, "level": "proficient", "avg_total": 84.0, "weak_areas": [], "strengths": []}
    text = MemoryService.build_learner_profile_text(profile)
    assert "doing well" in text
    assert "fuller answers" in text


def test_profile_includes_weak_areas_and_recurring_feedback():
    profile = {
        "attempts": 4, "level": "developing", "avg_total": 55.0,
        "weak_areas": [("efficiency focus", 42.0), ("history taking", 48.5)],
        "strengths": [("communication empathy", 88.0)],
        "recurring_improvements": [("Screen red flags early", 3)],
    }
    text = MemoryService.build_learner_profile_text(profile)
    assert "efficiency focus (42.0)" in text
    assert "communication empathy (88.0)" in text
    assert "Screen red flags early (x3)" in text


def test_level_thresholds_come_from_avg_total():
    import asyncio
    from unittest.mock import patch

    async def payloads(score):
        return [_attempt(score, {"history_taking": {"score": 60, "max": 100}})]

    for score, expected in ((30, "struggling"), (55, "developing"), (85, "proficient")):
        with patch.object(MemoryService, "_all_memory_payloads", lambda _sid, s=score: payloads(s)):
            prof = asyncio.run(MemoryService.build_learner_profile(1))
        assert prof["level"] == expected, (score, prof["level"])
        assert prof["attempts"] == 1
