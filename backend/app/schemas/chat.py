from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    case_id: str = Field(min_length=1, max_length=128)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)


class MessageOut(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    turn_index: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionOut(BaseModel):
    id: int
    user_id: int
    case_id: str
    status: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = []

    model_config = {"from_attributes": True}


class ChatSessionDetail(ChatSessionOut):
    """Session detail, including the latest scored attempt if one exists."""

    latest_attempt: DiagnosisAttemptOut | None = None


class ChatTurnResponse(BaseModel):
    session_id: int
    user_message: MessageOut
    assistant_message: MessageOut
    memory_context_used: list[dict[str, Any]] = []
    case_context_used: dict[str, Any] = {}
    # Set when the patient reply came from the local fallback rather than the model.
    degraded: bool = False
    degraded_reason: str | None = None


class DiagnosisSubmit(BaseModel):
    diagnosis: str = Field(min_length=1)


class DiagnosisAttemptOut(BaseModel):
    id: int
    session_id: int
    user_id: int
    case_id: str
    submitted_diagnosis: str
    is_correct: bool
    diagnosis_score: float
    process_score: float
    total_score: float
    rubric_json: dict[str, Any]
    feedback: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LeaderboardEntry(BaseModel):
    user_id: int
    name: str
    attempts: int
    total_score: float
    average_score: float
    best_score: float
