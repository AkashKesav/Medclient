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


def test_profile_includes_weak_areas_and_not_free_text_feedback():
    """The patient prompt gets structured signals only.

    recurring_improvements is evaluator free text and routinely names the diagnosis
    (e.g. "Consider type 1 diabetes mellitus..."), so it must never reach the
    simulated patient, which could echo it back as a hint.
    """
    profile = {
        "attempts": 4, "level": "developing", "avg_total": 55.0,
        "weak_areas": [("efficiency focus", 42.0), ("history taking", 48.5)],
        "strengths": [("communication empathy", 88.0)],
        "recurring_improvements": [("Consider type 1 diabetes mellitus in a young adult", 3)],
    }
    text = MemoryService.build_learner_profile_text(profile)
    assert "efficiency focus (42.0)" in text
    assert "communication empathy (88.0)" in text
    assert "diabetes" not in text.lower()
    assert "Consider type 1" not in text


def test_level_thresholds_come_from_avg_total():
    import asyncio
    from unittest.mock import patch

    def payloads(_db, _sid, score=None):
        return [_attempt(score, {"history_taking": {"score": 60, "max": 100}})]

    for score, expected in ((30, "struggling"), (55, "developing"), (85, "proficient")):
        with patch.object(
            MemoryService, "_attempt_payloads_from_db", lambda _db, _sid, s=score: payloads(None, None, s)
        ):
            prof = asyncio.run(MemoryService.build_learner_profile(1, db=object()))
        assert prof["level"] == expected, (score, prof["level"])
        assert prof["attempts"] == 1


def test_profile_without_db_is_empty():
    """The profile now aggregates Postgres; without a session there is nothing to read."""
    import asyncio

    prof = asyncio.run(MemoryService.build_learner_profile(1))
    assert prof["attempts"] == 0
    assert prof["level"] == "unknown"


def test_profile_excludes_heuristic_attempts():
    import asyncio
    from unittest.mock import patch

    def payloads(_db, _sid):
        return [
            _attempt(80, {"history_taking": {"score": 80, "max": 100}}),
            {
                "kind": "attempt_outcome",
                "score": 10,
                "rubric": {
                    "rubric": {"history_taking": {"score": 10, "max": 100}},
                    "areas_for_improvement": [],
                    "strengths": [],
                    "score_source": "deterministic_fallback",
                    "degraded": True,
                },
            },
        ]

    with patch.object(MemoryService, "_attempt_payloads_from_db", payloads):
        prof = asyncio.run(MemoryService.build_learner_profile(1, db=object()))
    assert prof["attempts"] == 2
    assert prof["avg_total"] == 80.0
    assert prof["level"] == "proficient"
