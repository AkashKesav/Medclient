import asyncio

from app.services.memory_service import MemoryService


def test_memory_retrieve_returns_empty_when_no_embedding(monkeypatch):
    async def fake_embed(_text: str):
        return []

    monkeypatch.setattr("app.services.memory_service.embedding_service.embed_text", fake_embed)
    result = asyncio.run(MemoryService.retrieve_student_memory(student_id=1, query="hello", limit=3))
    assert result == []


def test_memory_record_and_retrieve_with_mocked_stores(monkeypatch):
    captured = {}

    async def fake_embed(_text: str):
        return [0.1, 0.2, 0.3]

    def fake_search(*, student_id: int, query_vector: list[float], limit: int, **_kw):
        captured["search"] = {"student_id": student_id, "vector": query_vector, "limit": limit}
        return [{"id": "p1", "score": 0.9, "payload": {"kind": "attempt_outcome", "text": "prior weakness: red flags"}}]

    def fake_upsert(point_id: str, vector: list[float], payload: dict):
        captured["upsert"] = {"point_id": point_id, "vector": vector, "payload": payload}
        return True

    monkeypatch.setattr("app.services.memory_service.embedding_service.embed_text", fake_embed)
    monkeypatch.setattr("app.services.memory_service.qdrant_store.search", fake_search)
    monkeypatch.setattr("app.services.memory_service.qdrant_store.upsert_memory", fake_upsert)

    results = asyncio.run(MemoryService.retrieve_student_memory(student_id=7, query="chest pain", limit=2))
    assert len(results) == 1
    assert captured["search"]["student_id"] == 7
    assert captured["search"]["limit"] == 2

    ok = asyncio.run(
        MemoryService.record_memory(
            student_id=7,
            session_id=3,
            case_id="case-chest-pain-001",
            kind="turn_summary",
            text="Asked about onset and radiation",
            tags=["chat_turn"],
        )
    )
    assert ok is True
    assert captured["upsert"]["payload"]["student_id"] == 7
    assert captured["upsert"]["payload"]["kind"] == "turn_summary"
