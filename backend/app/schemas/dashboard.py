from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DashboardStats(BaseModel):
    attempts_count: int = 0
    average_score: float = 0.0
    best_score: float = 0.0
    # Attempts that were actually evaluated by the model. When this is lower than
    # attempts_count, the rest were scored by the heuristic fallback and are excluded
    # from the average/best so a synthetic number is never presented as a measured one.
    scored_attempts_count: int = 0


class PreviousScore(BaseModel):
    attempt_id: int
    session_id: int
    case_id: str
    case_title: str | None = None
    total_score: float
    diagnosis_score: float
    process_score: float
    feedback: str = ""
    created_at: datetime


class DashboardSummary(BaseModel):
    previous_score: PreviousScore | None = None
    stats: DashboardStats
    recent_attempts: list[PreviousScore] = []


class SessionHistoryItem(BaseModel):
    session_id: int
    case_id: str
    case_title: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    latest_total_score: float | None = None


class RandomSessionResponse(BaseModel):
    session: dict[str, Any]
    case: dict[str, Any]
    entry_animation: str = "hospital_room_vertical"
    case_source: str = "generated"


class PatternItem(BaseModel):
    label: str
    value: float | int | str
    detail: str | None = None


class PatternsResponse(BaseModel):
    total_attempts: int = 0
    # Every submission, including ones the model could not evaluate. `total_attempts` counts
    # only model-scored attempts, which is what the rubric aggregates below are based on.
    total_attempts_submitted: int = 0
    weak_areas: list[PatternItem] = []
    common_mistakes: list[PatternItem] = []
    strengths: list[PatternItem] = []
    score_trend: list[dict[str, Any]] = []
