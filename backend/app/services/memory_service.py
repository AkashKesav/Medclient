from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy import select

from app.core.config import get_settings
from app.db.dgraph import dgraph_store
from app.db.qdrant import qdrant_store
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)

RUBRIC_LABELS = {
    "history_taking": "history taking",
    "question_quality": "question quality",
    "clinical_reasoning": "clinical reasoning",
    "communication_empathy": "communication and empathy",
    "efficiency_focus": "efficiency and focus",
    "diagnosis_accuracy": "diagnosis accuracy",
}


class MemoryService:
    @staticmethod
    async def retrieve_student_memory(
        student_id: int,
        query: str,
        limit: int = 5,
        *,
        kind: str | None = None,
        exclude_session_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant past learning signals for a student (Qdrant-backed)."""
        try:
            query_vector = await embedding_service.embed_text(query)
            if not query_vector:
                return []
            return qdrant_store.search(
                student_id=student_id,
                query_vector=query_vector,
                limit=limit,
                kind=kind,
                exclude_session_id=exclude_session_id,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Memory retrieval failed; continuing without memory: %s", exc)
            return []

    @staticmethod
    async def retrieve_verified_memory(
        student_id: int,
        case_id: str,
        query: str,
        limit: int = 5,
        *,
        session_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Graph-verified recall: Qdrant proposes memories, Dgraph decides relevance.

        Vector similarity alone cannot tell whether a retrieved memory is clinically
        connected to the current case - two cardiology presentations can embed almost
        identically while one is ACS and the other pericarditis. Each memory is tagged
        `same_case`, `shares_concepts` (with an overlap count) or `unrelated`, and
        unrelated memories are dropped.

        Verification can only *reject* when the graph has evidence. If Dgraph is down or
        the case has no concept edges, memories are kept and marked `unverified` rather
        than silently discarding a student's entire history.
        """
        settings = get_settings()
        memories = await MemoryService.retrieve_student_memory(
            student_id,
            query,
            limit,
            kind="attempt_outcome",
            exclude_session_id=session_id,
        )
        if not memories:
            return []

        concept_uids: list[str] = []
        related: dict[str, dict[str, Any]] = {}
        graph_available = dgraph_store.client is not None
        if graph_available:
            try:
                concept_uids = dgraph_store.case_concept_uids(case_id)
                if concept_uids:
                    related = dgraph_store.related_cases(concept_uids, exclude_case_id=case_id)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Graph verification failed; keeping memories unverified: %s", exc)
                concept_uids = []

        can_verify = graph_available and bool(concept_uids)
        verified: list[dict[str, Any]] = []
        for item in memories:
            payload = item.get("payload") or {}
            memory_case = str(payload.get("case_id") or "")
            if memory_case and memory_case == case_id:
                item["relevance"] = "same_case"
                item["shared_concepts"] = None
            elif can_verify:
                info = related.get(memory_case)
                if info and info.get("shared", 0) >= settings.memory_graph_min_shared:
                    item["relevance"] = "shares_concepts"
                    item["shared_concepts"] = info.get("shared")
                else:
                    item["relevance"] = "unrelated"
                    item["shared_concepts"] = 0
                    if settings.memory_graph_required:
                        continue
            else:
                item["relevance"] = "unverified"
                item["shared_concepts"] = None
            verified.append(item)
        return verified

    @staticmethod
    def build_memory_context_summary(memories: list[dict[str, Any]]) -> str:
        """Render recalled memories for the evaluator, which already knows ground truth."""
        if not memories:
            return "No prior student memory found."
        lines = []
        for m in memories[:5]:
            payload = m.get("payload", m)
            kind = payload.get("kind", "memory")
            text = payload.get("text") or payload.get("summary") or str(payload)
            score = payload.get("score")
            score_txt = f" score={score}" if score is not None else ""
            relevance = m.get("relevance")
            relevance_txt = f" [{relevance}]" if relevance else ""
            lines.append(f"- [{kind}{score_txt}]{relevance_txt} {text}")
        return "\n".join(lines)

    @staticmethod
    def _sanitize_for_patient(memories: list[dict[str, Any]]) -> str:
        """Behavioural-only summary for the simulated patient.

        The raw memory text contains the student's previously submitted diagnosis, whether
        it was correct, and evaluator feedback. Any of that would leak the current answer
        when the recalled case is clinically similar, so only the count of related attempts
        and the fixed rubric dimension names survive. Case titles, diagnoses and free-text
        feedback are never emitted.
        """
        if not memories:
            return ""
        totals: list[float] = []
        area_scores: dict[str, list[float]] = {}
        for m in memories:
            payload = m.get("payload") or {}
            score = payload.get("score")
            if isinstance(score, (int, float)):
                totals.append(float(score))
            rubric = payload.get("rubric") or {}
            rubric_map = rubric.get("rubric") if isinstance(rubric.get("rubric"), dict) else {}
            if isinstance(rubric_map, dict):
                for name, crit in rubric_map.items():
                    if not isinstance(crit, dict):
                        continue
                    if "backfilled" in str(crit.get("comment") or "").lower():
                        continue
                    if isinstance(crit.get("score"), (int, float)) and name in RUBRIC_LABELS:
                        area_scores.setdefault(name, []).append(float(crit["score"]))

        lines = [f"- Prior attempts on clinically related presentations: {len(memories)}."]
        if totals:
            avg = round(sum(totals) / len(totals))
            lines.append(f"- Average score on those: {avg}/100.")
        ranked = sorted(((k, sum(v) / len(v)) for k, v in area_scores.items()), key=lambda x: x[1])
        weakest = [RUBRIC_LABELS[k] for k, _ in ranked[:2]]
        if weakest:
            lines.append(f"- On those cases this student was weakest at: {', '.join(weakest)}.")
            guidance = {
                "history taking": "do not volunteer symptoms; make them ask",
                "question quality": "answer only what is asked, briefly",
                "clinical reasoning": "reveal findings only when the question points at them",
                "efficiency and focus": "be concise; do not offer extra detail",
                "diagnosis accuracy": "stay neutral and do not hint at the diagnosis",
                "communication and empathy": "answer plainly without reassurance",
            }
            tips = [guidance[k] for k in weakest if k in guidance]
            if tips:
                lines.append(f"- Guidance: {tips[0]}.")
        return "\n".join(lines[:4])[:300]

    @staticmethod
    def _attempt_payloads_from_db(db: Any, student_id: int) -> list[dict[str, Any]]:
        """Read scored attempts from Postgres, shaped like the old Qdrant payloads.

        Postgres is the source of truth for attempts and holds a richer rubric_json than
        the Qdrant copy, so the learner profile aggregates from here. The previous
        implementation scrolled the first 256 points of the whole Qdrant collection with
        no filter, so any student past that boundary silently got an empty profile.
        """
        from app.models.attempt import DiagnosisAttempt

        rows = db.scalars(select(DiagnosisAttempt).where(DiagnosisAttempt.user_id == student_id)).all()
        return [
            {"kind": "attempt_outcome", "score": row.total_score, "rubric": row.rubric_json or {}}
            for row in rows
        ]

    @staticmethod
    async def build_learner_profile(student_id: int, db: Any = None) -> dict[str, Any]:
        """Summarise a student's scored history into an actionable learner profile.

        The raw memory points are transcript excerpts ("Student asked: ... Patient replied: ..."),
        which tell the simulated patient nothing about how to pitch itself. This aggregates the
        scored attempts instead: overall level, weakest/strongest rubric areas, and the recurring
        improvement notes, so the patient can actually adapt difficulty.
        """
        empty = {"attempts": 0, "level": "unknown", "avg_total": None, "weak_areas": [], "strengths": []}
        if db is None:
            return empty
        try:
            payloads = MemoryService._attempt_payloads_from_db(db, student_id)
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
        # Deliberately NOT rendering profile["recurring_improvements"] here. That field is
        # free-text evaluator feedback, and the evaluator sees the ground truth, so entries
        # read like "Consider type 1 diabetes mellitus in a young adult...". This text goes
        # into the simulated patient's prompt, which must not know the diagnosis; the patient
        # could otherwise echo it back and hand the student the answer. Only the fixed rubric
        # dimension names above are safe. The raw feedback stays on the profile dict for
        # analytics/dashboards, which are student-facing and want it.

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
        dedupe_key: str | None = None,
    ) -> bool:
        """Best-effort memory write (embed + upsert to Qdrant).

        A deterministic `dedupe_key` makes the write idempotent: re-scoring an attempt or
        retrying a turn overwrites the same point instead of adding a duplicate that would
        inflate the learner profile.
        """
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
            point_id = str(uuid5(NAMESPACE_URL, dedupe_key)) if dedupe_key else str(uuid4())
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
