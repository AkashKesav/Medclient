from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.postgres import Base


class LoginFailure(Base):
    """Per-account login failure counter, shared across workers.

    Kept in Postgres rather than process memory so every uvicorn worker sees the same
    lockout state; an in-process counter lets an attacker multiply the allowed attempts
    by the worker count.
    """

    __tablename__ = "login_failures"

    identifier: Mapped[str] = mapped_column(String(255), primary_key=True)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_failure_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_failure_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
