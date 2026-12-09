from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.postgres import Base


class GeneratedCase(Base):
    """Durable snapshot of a case that is not part of the static seed set.

    Random cases were previously only held in a process-local dict plus Dgraph. If the
    Dgraph write failed and the process restarted, a session's case_id no longer resolved
    and scoring fell through to `diagnosis: "Unknown"` — a real submission scored against
    nothing instead of failing loudly. Persisting the payload here makes a case always
    resolvable for as long as a session references it.
    """

    __tablename__ = "generated_cases"

    case_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
