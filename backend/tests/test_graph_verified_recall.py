import asyncio

from app.db.dgraph import dgraph_store
from app.services.memory_service import MemoryService

CURRENT = "case-current"


def _mem(case_id, text="prior attempt", score=40.0, rubric=None):
    return {
        "id": f"p-{case_id}",
        "score": 0.9,
        "payload": {
            "kind": "attempt_outcome",
            "case_id": case_id,
            "text": text,
            "score": score,
            "rubric": rubric or {},
        },
    }


def _patch_recall(monkeypatch, memories, concept_uids, related):
    async def fake_retrieve(_sid, _query, _limit, **_kw):
        return [dict(m) for m in memories]

    monkeypatch.setattr(MemoryService, "retrieve_student_memory", fake_retrieve)
    monkeypatch.setattr(dgraph_store, "client", object())
    monkeypatch.setattr(dgraph_store, "case_concept_uids", lambda _cid: concept_uids)
    monkeypatch.setattr(dgraph_store, "related_cases", lambda uids, exclude_case_id=None: related)


def test_unrelated_memory_is_dropped(monkeypatch):
    """A vector-similar memory from a case the graph cannot connect must not survive."""

    _patch_recall(
        monkeypatch,
        [_mem(CURRENT), _mem("case-related"), _mem("case-other")],
        concept_uids=["0x1"],
        related={"case-related": {"shared": 2, "title": "T"}},
    )
    out = asyncio.run(MemoryService.retrieve_verified_memory(1, CURRENT, "q", limit=5))
    cases = [m["payload"]["case_id"] for m in out]
    assert "case-other" not in cases
    assert "case-related" in cases
    assert CURRENT in cases


def test_relevance_tags_are_attached(monkeypatch):
    _patch_recall(
        monkeypatch,
        [_mem(CURRENT), _mem("case-related")],
        concept_uids=["0x1"],
        related={"case-related": {"shared": 3, "title": "T"}},
    )
    out = asyncio.run(MemoryService.retrieve_verified_memory(1, CURRENT, "q", limit=5))
    by_case = {m["payload"]["case_id"]: m for m in out}
    assert by_case[CURRENT]["relevance"] == "same_case"
    assert by_case["case-related"]["relevance"] == "shares_concepts"
    assert by_case["case-related"]["shared_concepts"] == 3


def test_no_graph_evidence_keeps_memories(monkeypatch):
    """Verification may only reject on evidence; no concept edges means keep, not drop."""
    _patch_recall(
        monkeypatch,
        [_mem("case-a"), _mem("case-b")],
        concept_uids=[],
        related={},
    )
    out = asyncio.run(MemoryService.retrieve_verified_memory(1, CURRENT, "q", limit=5))
    assert len(out) == 2
    assert all(m["relevance"] == "unverified" for m in out)


def test_dgraph_unavailable_keeps_memories(monkeypatch):
    async def fake_retrieve(_sid, _query, _limit, **_kw):
        return [_mem("case-a")]

    monkeypatch.setattr(MemoryService, "retrieve_student_memory", fake_retrieve)
    monkeypatch.setattr(dgraph_store, "client", None)
    out = asyncio.run(MemoryService.retrieve_verified_memory(1, CURRENT, "q", limit=5))
    assert len(out) == 1


def test_sanitizer_never_leaks_diagnosis_title_or_feedback(monkeypatch):
    """The patient prompt must not learn a prior answer, case title or free-text feedback."""
    memories = [
        {
            "id": "1",
            "score": 0.9,
            "relevance": "shares_concepts",
            "payload": {
                "kind": "attempt_outcome",
                "case_id": "case-x",
                "text": (
                    "Case: Fever and productive cough in an older adult. "
                    "Submitted diagnosis: Community-acquired pneumonia. Correct=False. "
                    "Feedback: Missed red flag screening; consider PE."
                ),
                "score": 25.0,
                "rubric": {
                    "rubric": {
                        "history_taking": {"score": 30, "max": 100},
                        "efficiency_focus": {"score": 20, "max": 100},
                    },
                    "areas_for_improvement": ["Consider pulmonary embolism"],
                },
            },
        }
    ]
    out = MemoryService._sanitize_for_patient(memories)
    lowered = out.lower()
    for leaked in (
        "pneumonia",
        "fever and productive cough",
        "submitted diagnosis",
        "correct=",
        "feedback",
        "pulmonary embolism",
        "case-x",
    ):
        assert leaked not in lowered, leaked
    assert "related presentations: 1" in lowered
    assert "history taking" in lowered


def test_sanitizer_empty_when_no_memories():
    assert MemoryService._sanitize_for_patient([]) == ""


def test_dedup_key_is_deterministic(monkeypatch):
    """Re-scoring an attempt must overwrite its point instead of adding a duplicate."""
    seen = []

    async def fake_embed(_text):
        return [0.1, 0.2]

    monkeypatch.setattr("app.services.memory_service.embedding_service.embed_text", fake_embed)
    monkeypatch.setattr(
        "app.services.memory_service.qdrant_store.upsert_memory",
        lambda point_id, vector, payload: seen.append(point_id) or True,
    )

    async def write():
        for _ in range(2):
            await MemoryService.record_memory(
                student_id=1,
                session_id=2,
                case_id="c",
                kind="attempt_outcome",
                text="x",
                dedupe_key="attempt:42",
            )

    asyncio.run(write())
    assert len(seen) == 2
    assert seen[0] == seen[1]


def test_distinct_dedup_keys_produce_distinct_ids(monkeypatch):
    seen = []

    async def fake_embed(_text):
        return [0.1, 0.2]

    monkeypatch.setattr("app.services.memory_service.embedding_service.embed_text", fake_embed)
    monkeypatch.setattr(
        "app.services.memory_service.qdrant_store.upsert_memory",
        lambda point_id, vector, payload: seen.append(point_id) or True,
    )
    asyncio.run(
        MemoryService.record_memory(
            student_id=1, session_id=2, case_id="c", kind="turn_summary", text="x", dedupe_key="turn:1:0"
        )
    )
    asyncio.run(
        MemoryService.record_memory(
            student_id=1, session_id=2, case_id="c", kind="turn_summary", text="x", dedupe_key="turn:1:1"
        )
    )
    assert seen[0] != seen[1]
