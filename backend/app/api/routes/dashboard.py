from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.postgres import get_db
from app.models.attempt import DiagnosisAttempt
from app.models.chat import ChatSession
from app.models.user import User
from app.schemas.dashboard import DashboardStats, DashboardSummary, PreviousScore
from app.services.case_service import CaseService
from app.services.scoring_service import ScoringService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> DashboardSummary:
    attempts = list(
        db.scalars(
            select(DiagnosisAttempt)
            .where(DiagnosisAttempt.user_id == current_user.id)
            .order_by(DiagnosisAttempt.created_at.desc(), DiagnosisAttempt.id.desc())
        ).all()
    )

    # The student's own attempt count must be honest: every submission counts, including ones
    # the model could not evaluate. Average/best, however, are computed only from attempts the
    # model actually scored, so a heuristic number is never shown as a measured result.
    all_attempts = attempts
    attempts = [
        a for a in all_attempts
        if ScoringService.attempt_is_model_scored({**(a.rubric_json or {}), "feedback": a.feedback})
    ]

    scored = attempts
    stats = DashboardStats(
        attempts_count=len(all_attempts),
        scored_attempts_count=len(scored),
        average_score=round(sum(a.total_score for a in scored) / len(scored), 2) if scored else 0.0,
        best_score=round(max((a.total_score for a in scored), default=0.0), 2),
    )

    # Resolve all referenced cases in one Dgraph round-trip instead of one per attempt.
    selected = attempts[:6]
    cases_by_id = CaseService.get_cases([a.case_id for a in selected], db=db)

    def to_prev(a: DiagnosisAttempt) -> PreviousScore:
        case = cases_by_id.get(a.case_id) or {}
        return PreviousScore(
            attempt_id=a.id,
            session_id=a.session_id,
            case_id=a.case_id,
            case_title=case.get("title"),
            total_score=a.total_score,
            diagnosis_score=a.diagnosis_score,
            process_score=a.process_score,
            feedback=a.feedback or "",
            created_at=a.created_at,
        )

    previous = to_prev(attempts[0]) if attempts else None
    recent = [to_prev(a) for a in attempts[:5]]
    return DashboardSummary(previous_score=previous, stats=stats, recent_attempts=recent)
