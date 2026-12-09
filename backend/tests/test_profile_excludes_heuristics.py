import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.memory_service import MemoryService


def _payload(score, *, source=None, backfilled=False, kind="attempt_outcome"):
    crit = {"score": score, "max": 100, "comment": "ok"}
    if backfilled:
        crit = {"score": score, "max": 100, "comment": "Not reported by the evaluator; backfilled with the process score."}
    return {
        "kind": kind,
        "score": score,
        "rubric": {
            "rubric": {"history_taking": crit},
            "score_source": source,
            "strengths": [],
            "areas_for_improvement": [],
        },
    }


def test_heuristic_attempts_are_excluded_from_level(monkeypatch):
    """A synthesized fallback score must not classify the student."""
    import asyncio

    payloads = [
        _payload(95, source=None),                 # model-scored
        _payload(4, source="deterministic_fallback"),   # heuristic, must be ignored
        _payload(2, source="deterministic_fallback"),
    ]

    async def fake(_sid):
        return payloads

    monkeypatch.setattr(MemoryService, "_all_memory_payloads", fake)
    profile = asyncio.run(MemoryService.build_learner_profile(1))
    assert profile["avg_total"] == 95.0
    assert profile["level"] == "proficient"


def test_all_heuristic_attempts_yield_unknown_level(monkeypatch):
    import asyncio

    async def fake(_sid):
        return [_payload(4, source="deterministic_fallback")]

    monkeypatch.setattr(MemoryService, "_all_memory_payloads", fake)
    profile = asyncio.run(MemoryService.build_learner_profile(1))
    assert profile["level"] == "unknown"
    assert profile["attempts"] == 1  # still counted, just not trusted


def test_backfilled_rubric_dimensions_excluded_from_weak_areas(monkeypatch):
    import asyncio

    async def fake(_sid):
        return [_payload(50, source=None, backfilled=True)]

    monkeypatch.setattr(MemoryService, "_all_memory_payloads", fake)
    profile = asyncio.run(MemoryService.build_learner_profile(1))
    assert profile["weak_areas"] == []
