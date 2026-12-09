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
    async def build_learner_profile(student_id: int) -> dict[str, Any]:
        """Summarise a student's scored history into an actionable learner profile.

        The raw memory points are transcript excerpts ("Student asked: ... Patient replied: ..."),
        which tell the simulated patient nothing about how to pitch itself. This aggregates the
        scored attempts instead: overall level, weakest/strongest rubric areas, and the recurring
        improvement notes, so the patient can actually adapt difficulty.
        """
        empty = {"attempts": 0, "level": "unknown", "avg_total": None, "weak_areas": [], "strengths": []}
        try:
            payloads = await MemoryService._all_memory_payloads(student_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Learner profile aggregation failed: %s", exc)
            return empty

        attempts = [p for p in payloads if p.get("kind") == "attempt_outcome"]
        if not attempts:
            return empty

        # Only trust attempts a model actually evaluated. A heuristic-fallback score is
        # synthesized locally, so including it would classify a student as "struggling"
        # from a number no evaluator produced.
        from app.services.scoring_service import ScoringService

        model_attempts = [
            p for p in attempts
            if ScoringService.attempt_is_model_scored(p.get("rubric"))
        ]
        if not model_attempts:
            return {**empty, "attempts": len(attempts)}

        totals = [float(p.get("score")) for p in model_attempts if isinstance(p.get("score"), (int, float))]
        avg_total = round(sum(totals) / len(totals), 1) if totals else None

        area_scores: dict[str, list[float]] = {}
        improvement_counts: dict[str, int] = {}
        strength_counts: dict[str, int] = {}
        for p in model_attempts:
            rubric = p.get("rubric") or {}
            rubric_map = rubric.get("rubric") if isinstance(rubric.get("rubric"), dict) else rubric
            if isinstance(rubric_map, dict):
                for name, crit in rubric_map.items():
                    if isinstance(crit, dict) and isinstance(crit.get("score"), (int, float)):
                        if "backfilled" in str(crit.get("comment") or "").lower():
                            continue
                        area_scores.setdefault(name, []).append(float(crit["score"]))
            for item in (rubric.get("areas_for_improvement") or []):
                if isinstance(item, str) and item.strip():
                    improvement_counts[item.strip()] = improvement_counts.get(item.strip(), 0) + 1
            for item in (rubric.get("strengths") or []):
                if isinstance(item, str) and item.strip():
                    strength_counts[item.strip()] = strength_counts.get(item.strip(), 0) + 1

        ranked = sorted(((k, sum(v) / len(v)) for k, v in area_scores.items()), key=lambda x: x[1])

        if avg_total is None:
            level = "unknown"
        elif avg_total < 45:
            level = "struggling"
        elif avg_total < 70:
            level = "developing"
        else:
            level = "proficient"

        return {
            "attempts": len(attempts),
            "level": level,
            "avg_total": avg_total,
            "weak_areas": [(k.replace("_", " "), round(v, 1)) for k, v in ranked[:2]],
            "strengths": [(k.replace("_", " "), round(v, 1)) for k, v in ranked[-2:][::-1]],
            "recurring_improvements": sorted(improvement_counts.items(), key=lambda x: -x[1])[:3],
            "recurring_strengths": sorted(strength_counts.items(), key=lambda x: -x[1])[:2],
        }

    @staticmethod
    async def _all_memory_payloads(student_id: int) -> list[dict[str, Any]]:
        from app.db.qdrant import qdrant_store

        client = qdrant_store.client
        if not client:
            return []
        settings = qdrant_store.settings
        points, _ = client.scroll(
            collection_name=settings.qdrant_collection,
            limit=256,
            with_payload=True,
            with_vectors=False,
        )
        return [p.payload for p in points if (p.payload or {}).get("student_id") == student_id]

    @staticmethod
    def build_learner_profile_text(profile: dict[str, Any]) -> str:
        """Render the learner profile as prompt-ready guidance for the patient simulation."""
        if not profile or not profile.get("attempts"):
            return (
                "No prior performance history for this student. Pitch the case at the stated "
                "difficulty and answer in a neutral, cooperative way."
            )
        lines = [
            f"- Prior scored attempts: {profile['attempts']} (average total {profile['avg_total']}/100 -> {profile['level']} learner)."
        ]
        if profile.get("weak_areas"):
            areas = ", ".join(f"{name} ({score})" for name, score in profile["weak_areas"])
            lines.append(f"- Weakest rubric areas: {areas}.")
        if profile.get("strengths"):
            areas = ", ".join(f"{name} ({score})" for name, score in profile["strengths"])
            lines.append(f"- Strengths: {areas}.")
        if profile.get("recurring_improvements"):
            notes = "; ".join(f"{text} (x{count})" for text, count in profile["recurring_improvements"])
            lines.append(f"- Evaluator feedback keeps repeating: {notes}.")

        level = profile.get("level")
        if level == "struggling":
            lines.append(
                "- Guidance: this student needs history-taking practice. Answer briefly and do NOT "
                "volunteer associated symptoms or risk factors; make them ask."
            )
        elif level == "developing":
            lines.append(
                "- Guidance: answer the question asked, disclose one or two details, and mention an "
                "associated symptom only when they ask about it."
            )
        elif level == "proficient":
            lines.append(
                "- Guidance: this student is doing well. Give fuller answers and volunteer relevant "
                "detail so they can practise harder reasoning."
            )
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
