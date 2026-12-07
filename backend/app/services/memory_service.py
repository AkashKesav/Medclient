from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.db.qdrant import qdrant_store
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)


class MemoryService:
    @staticmethod
    async def retrieve_student_memory(student_id: int, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Retrieve relevant past learning signals for a student (Qdrant-backed).

        This is called before LLM generation so the agent can adapt tone/difficulty/feedback.
        """
        try:
            query_vector = await embedding_service.embed_text(query)
            if not query_vector:
                return []
            return qdrant_store.search(student_id=student_id, query_vector=query_vector, limit=limit)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Memory retrieval failed; continuing without memory: %s", exc)
            return []

    @staticmethod
    def build_memory_context_summary(memories: list[dict[str, Any]]) -> str:
        if not memories:
            return "No prior student memory found."
        lines = []
        for m in memories[:5]:
            payload = m.get("payload", m)
            kind = payload.get("kind", "memory")
            text = payload.get("text") or payload.get("summary") or str(payload)
            score = payload.get("score")
            score_txt = f" score={score}" if score is not None else ""
            lines.append(f"- [{kind}{score_txt}] {text}")
        return "\n".join(lines)

    @staticmethod
    async def record_memory(
        *,
        student_id: int,
        session_id: int,
        case_id: str,
        kind: str,
        text: str,
        score: float | None = None,
        tags: list[str] | None = None,
        extra_payload: dict[str, Any] | None = None,
    ) -> bool:
        """Best-effort memory write (embed + upsert to Qdrant)."""
        try:
            vector = await embedding_service.embed_text(text)
            if not vector:
                return False
            payload: dict[str, Any] = {
                "student_id": student_id,
                "session_id": session_id,
                "case_id": case_id,
                "kind": kind,
                "text": text,
                "score": score,
                "tags": tags or [],
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            if extra_payload:
                payload.update(extra_payload)
            point_id = str(uuid4())
            return qdrant_store.upsert_memory(point_id=point_id, vector=vector, payload=payload)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Memory write failed; continuing without storing memory: %s", exc)
            return False

    @staticmethod
    async def record_outcome_memory(
        *,
        student_id: int,
        session_id: int,
        case_id: str,
        text: str,
        score: float,
        tags: list[str] | None = None,
    ) -> bool:
        """Compatibility wrapper for outcome memory writes."""
        return await MemoryService.record_memory(
            student_id=student_id,
            session_id=session_id,
            case_id=case_id,
            kind="attempt_outcome",
            text=text,
            score=score,
            tags=tags,
        )
