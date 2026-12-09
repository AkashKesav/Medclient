from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.postgres import get_db
from app.models.attempt import DiagnosisAttempt
from app.models.user import User
from app.schemas.dashboard import PatternItem, PatternsResponse
from app.services.scoring_service import ScoringService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/patterns", response_model=PatternsResponse)
def get_patterns(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> PatternsResponse:
    attempts = list(
        db.scalars(
            select(DiagnosisAttempt)
            .where(DiagnosisAttempt.user_id == current_user.id)
            .order_by(DiagnosisAttempt.created_at.asc(), DiagnosisAttempt.id.asc())
        ).all()
    )

    if not attempts:
        return PatternsResponse()

    # Aggregate rubric areas
    area_totals: dict[str, list[float]] = {}
    mistake_counter: Counter[str] = Counter()
    strength_counter: Counter[str] = Counter()

    # Only trust attempts a model actually evaluated. Heuristic-fallback scores are
    # synthesized locally, so counting or trending them presents invented numbers as results.
    trusted = [
        a for a in attempts
        if ScoringService.attempt_is_model_scored({**(a.rubric_json or {}), "feedback": a.feedback})
    ]

    for a in trusted:
        rubric = a.rubric_json or {}
        rubric_map = rubric.get("rubric") if isinstance(rubric.get("rubric"), dict) else rubric
        if isinstance(rubric_map, dict):
            for k, v in rubric_map.items():
                if isinstance(v, dict) and "score" in v:
                    comment = str(v.get("comment") or "")
                    if "backfilled" in comment.lower():
                        continue
                    try:
                        area_totals.setdefault(k, []).append(float(v.get("score", 0)))
                    except Exception:
                        pass
                elif isinstance(v, (int, float)):
                    area_totals.setdefault(k, []).append(float(v))
        for s in (rubric.get("strengths") or []):
            if isinstance(s, str) and s.strip():
                strength_counter[s.strip()] += 1
        for m in (rubric.get("areas_for_improvement") or []):
            if isinstance(m, str) and m.strip():
                mistake_counter[m.strip()] += 1
        # also parse feedback lightly for empty case
        if not rubric.get("areas_for_improvement") and a.process_score < 60:
            mistake_counter["Improve history-taking structure and coverage"] += 1

    weak_areas = []
    for k, vals in area_totals.items():
        avg = sum(vals) / len(vals)
        weak_areas.append((k, avg))
    weak_areas.sort(key=lambda x: x[1])
    weak_items = [PatternItem(label=k.replace("_", " ").title(), value=round(avg, 1), detail="Average rubric score") for k, avg in weak_areas[:5]]

    common_mistakes = [PatternItem(label=k, value=v, detail="Times noted") for k, v in mistake_counter.most_common(5)]
    strengths = [PatternItem(label=k, value=v, detail="Times noted") for k, v in strength_counter.most_common(5)]

    trend = [
        {
            "attempt_id": a.id,
            "date": a.created_at.date().isoformat() if a.created_at else None,
            "total_score": a.total_score,
            "diagnosis_score": a.diagnosis_score,
            "process_score": a.process_score,
        }
        for a in trusted[-10:]
    ]

    return PatternsResponse(
        total_attempts=len(trusted),
        weak_areas=weak_items,
        common_mistakes=common_mistakes,
        strengths=strengths,
        score_trend=trend,
        total_attempts_submitted=len(attempts),
    )
