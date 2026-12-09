import asyncio

from app.db.qdrant import qdrant_store
from app.services.memory_service import MemoryService


def test_search_filters_results_below_min_score(monkeypatch):
    """An unrelated query must not inject weak matches into the prompt as 'relevant' memory."""

    class FakePoint:
        def __init__(self, pid, score):
            self.id = pid
            self.score = score
            self.payload = {"kind": "turn_summary", "text": f"point {pid}"}

    class FakeResult:
        points = [FakePoint("strong", 0.61), FakePoint("weak", 0.24), FakePoint("borderline", 0.30)]

    class FakeClient:
        def query_points(self, **_kwargs):
            return FakeResult()

    monkeypatch.setattr(qdrant_store, "client", FakeClient())
    monkeypatch.setattr(qdrant_store.settings, "memory_min_score", 0.30, raising=False)

    results = qdrant_store.search(student_id=1, query_vector=[0.1, 0.2, 0.3], limit=5)
    ids = [r["id"] for r in results]
    assert "strong" in ids
    assert "weak" not in ids
    # >= threshold is kept (cosine exactly at the floor is still a match)
    assert "borderline" in ids


def test_search_returns_all_when_threshold_disabled(monkeypatch):
    class FakePoint:
        def __init__(self, pid, score):
            self.id = pid
            self.score = score
            self.payload = {"text": pid}

    class FakeResult:
        points = [FakePoint("a", 0.9), FakePoint("b", 0.05)]

    class FakeClient:
        def query_points(self, **_kwargs):
            return FakeResult()

    monkeypatch.setattr(qdrant_store, "client", FakeClient())
    monkeypatch.setattr(qdrant_store.settings, "memory_min_score", 0.0, raising=False)

    results = qdrant_store.search(student_id=1, query_vector=[0.1], limit=5)
    assert len(results) == 2


def test_memory_summary_reports_no_memory_when_empty():
    assert MemoryService.build_memory_context_summary([]) == "No prior student memory found."


def test_retrieve_returns_empty_without_embedding(monkeypatch):
    async def fake_embed(_text):
        return []

    monkeypatch.setattr("app.services.memory_service.embedding_service.embed_text", fake_embed)
    assert asyncio.run(MemoryService.retrieve_student_memory(student_id=1, query="x", limit=3)) == []
