from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.postgres import Base


class DiagnosisAttempt(Base):
    __tablename__ = "diagnosis_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    case_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)

    submitted_diagnosis: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    diagnosis_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # major weight
    process_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)    # step marks
    total_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    rubric_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("ChatSession", back_populates="diagnosis_attempts")
    user = relationship("User", back_populates="diagnosis_attempts")
