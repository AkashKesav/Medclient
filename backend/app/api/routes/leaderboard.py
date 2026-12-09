from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.postgres import get_db
from app.models.attempt import DiagnosisAttempt
from app.models.user import User
from app.schemas.chat import LeaderboardEntry

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])


def _model_scored():
    """Exclude attempts whose scores were produced by the local heuristic fallback.

    `rubric_json->>'score_source'` is text, so this works on Postgres without relying on
    JSON boolean coercion. A missing key yields NULL, which the filter keeps, so attempts
    written before the flag existed stay counted.
    """
    return func.coalesce(DiagnosisAttempt.rubric_json.op("->>")("score_source"), "") != "deterministic_fallback"


@router.get("", response_model=list[LeaderboardEntry])
def get_leaderboard(
    limit: int = Query(default=50, ge=1, le=200, description="Max rows to return."),
    offset: int = Query(default=0, ge=0, description="Rows to skip."),
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    # Only count attempts the model actually evaluated. Heuristic-fallback scores are
    # synthesized locally and would let a student rank on numbers no evaluator produced.
    stmt = (
        select(
            User.id.label("user_id"),
            User.name.label("name"),
            func.count(DiagnosisAttempt.id).label("attempts"),
            func.coalesce(func.sum(DiagnosisAttempt.total_score), 0.0).label("total_score"),
            func.coalesce(func.avg(DiagnosisAttempt.total_score), 0.0).label("average_score"),
            func.coalesce(func.max(DiagnosisAttempt.total_score), 0.0).label("best_score"),
        )
        .join(DiagnosisAttempt, DiagnosisAttempt.user_id == User.id)
        .where(_model_scored())
        .group_by(User.id, User.name)
        .order_by(func.coalesce(func.avg(DiagnosisAttempt.total_score), 0.0).desc(), func.count(DiagnosisAttempt.id).desc())
        .offset(offset)
        .limit(limit)
    )

    rows = db.execute(stmt).all()
    return [
        LeaderboardEntry(
            user_id=row.user_id,
            name=row.name,
            attempts=int(row.attempts),
            total_score=float(row.total_score),
            average_score=round(float(row.average_score), 2),
            best_score=float(row.best_score),
        )
        for row in rows
    ]
