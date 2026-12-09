from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.dgraph import dgraph_store
from app.models.generated_case import GeneratedCase
from app.services.case_data import DEFAULT_CASES

logger = logging.getLogger(__name__)

# Process-local cache for generated/random cases (helps when Dgraph is unavailable).
_GENERATED_CASE_CACHE: dict[str, dict[str, Any]] = {}


class CaseService:
    @staticmethod
    def cache_case(case: dict[str, Any], db: Session | None = None) -> None:
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            return
        _GENERATED_CASE_CACHE[case_id] = case
        if db is not None:
            CaseService.persist_case(db, case)

    @staticmethod
    def persist_case(db: Session, case: dict[str, Any]) -> bool:
        """Durably store a non-seed case so it is resolvable after a restart.

        Without this a generated case lived only in the process dict plus Dgraph; if the
        Dgraph write failed and the process restarted, the session's case_id stopped
        resolving and scoring silently used `diagnosis: "Unknown"`.
        """
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            return False
        try:
            existing = db.scalar(select(GeneratedCase).where(GeneratedCase.case_id == case_id))
            if existing:
                existing.payload = case
            else:
                db.add(GeneratedCase(case_id=case_id, payload=case))
            db.commit()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to persist generated case %s: %s", case_id, exc)
            db.rollback()
            return False

    @staticmethod
    def get_case(case_id: str, db: Session | None = None) -> dict[str, Any] | None:
        case = dgraph_store.get_case(case_id)
        if case:
            return case
        if case_id in _GENERATED_CASE_CACHE:
            return _GENERATED_CASE_CACHE[case_id]
        if db is not None:
            stored = CaseService._load_persisted_case(db, case_id)
            if stored:
                _GENERATED_CASE_CACHE[case_id] = stored
                return stored
        for item in DEFAULT_CASES:
            if item["case_id"] == case_id:
                return item
        return None

    @staticmethod
    def _load_persisted_case(db: Session, case_id: str) -> dict[str, Any] | None:
        try:
            row = db.scalar(select(GeneratedCase).where(GeneratedCase.case_id == case_id))
            return dict(row.payload) if row and row.payload else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load persisted case %s: %s", case_id, exc)
            return None

    @staticmethod
    def get_cases(case_ids: list[str], db: Session | None = None) -> dict[str, dict[str, Any]]:
        """Resolve many cases in one Dgraph query instead of one round-trip per id.

        `get_case` is a network call, so calling it per row in a history/dashboard list
        scales linearly with the number of rows. Any id that cannot be resolved is simply
        omitted from the mapping (callers fall back per id).
        """
        wanted = [str(cid) for cid in dict.fromkeys(case_ids) if cid]
        if not wanted:
            return {}

        resolved: dict[str, dict[str, Any]] = {}
        try:
            for case in dgraph_store.get_cases(wanted):
                cid = str(case.get("case_id") or "")
                if cid:
                    resolved[cid] = case
        except Exception:  # noqa: BLE001
            resolved = {}

        # Fall back per id for anything Dgraph did not return (persisted / cache / defaults).
        from app.services.case_data import DEFAULT_CASES

        defaults = {c["case_id"]: c for c in DEFAULT_CASES}
        for cid in wanted:
            if cid in resolved:
                continue
            if cid in _GENERATED_CASE_CACHE:
                resolved[cid] = _GENERATED_CASE_CACHE[cid]
            elif db is not None and (stored := CaseService._load_persisted_case(db, cid)):
                resolved[cid] = stored
                _GENERATED_CASE_CACHE[cid] = stored
            elif cid in defaults:
                resolved[cid] = defaults[cid]
        return resolved

    @staticmethod
    def list_cases() -> list[dict[str, Any]]:
        cases = dgraph_store.list_cases()
        if cases:
            # Public listing should not expose diagnosis or hidden rubric clues.
            return [CaseService.public_case(c) for c in cases]
        return [CaseService.public_case(c) for c in DEFAULT_CASES]

    @staticmethod
    def public_case(case: dict[str, Any]) -> dict[str, Any]:
        """Safe case shape for API/UI (no diagnosis or hidden rubric clues)."""
        return {
            "case_id": case.get("case_id"),
            "title": case.get("title"),
            "description": case.get("description"),
            "difficulty": case.get("difficulty"),
            "specialty": case.get("specialty"),
        }

    @staticmethod
    def get_case_context_for_prompt(case: dict[str, Any]) -> dict[str, Any]:
        """Context passed to LLM. Includes ground truth for evaluator; caller controls exposure."""
        return {
            "case_id": case.get("case_id"),
            "title": case.get("title"),
            "description": case.get("description"),
            "difficulty": case.get("difficulty"),
            "specialty": case.get("specialty"),
            "patient_persona": case.get("patient_persona"),
            "symptoms": case.get("symptoms", []),
            "key_findings": case.get("key_findings", []),
            "red_flags": case.get("red_flags", []),
            "ideal_questions": case.get("ideal_questions", []),
            "ground_truth_diagnosis": case.get("diagnosis"),
        }
