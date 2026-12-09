from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.login_failure import LoginFailure

logger = logging.getLogger(__name__)


def _safe_rollback(db: Session) -> None:
    # The session may be a lightweight double in tests; never let cleanup raise.
    try:
        db.rollback()
    except Exception:  # noqa: BLE001
        pass


class LoginThrottle:
    """Per-account login failure counter, persisted in Postgres.

    Stored in the database rather than process memory so every uvicorn worker shares the
    same lockout state. An in-process counter would let an attacker multiply the allowed
    attempts by the number of workers.

    Fails open: if the counter cannot be read (database hiccup) the login proceeds rather
    than locking every user out. bcrypt cost still applies.
    """

    @staticmethod
    def _key(identifier: str) -> str:
        return (identifier or "").strip().lower()

    @staticmethod
    def _window() -> timedelta:
        return timedelta(seconds=get_settings().login_lockout_seconds)

    def retry_after(self, db: Session, identifier: str) -> int:
        """Seconds the caller must wait, or 0 when not locked out."""
        settings = get_settings()
        key = self._key(identifier)
        if not key or settings.login_max_failures <= 0:
            return 0
        try:
            row = db.scalar(select(LoginFailure).where(LoginFailure.identifier == key))
            if not row:
                return 0
            now = datetime.now(timezone.utc)
            window_start = now - self._window()
            first = row.first_failure_at
            if first.tzinfo is None:
                first = first.replace(tzinfo=timezone.utc)
            if first < window_start:
                # Window elapsed: stale row, clear it.
                db.execute(delete(LoginFailure).where(LoginFailure.identifier == key))
                db.commit()
                return 0
            if row.failure_count < settings.login_max_failures:
                return 0
            remaining = (first + self._window() - now).total_seconds()
            return max(1, int(remaining) + 1)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Login throttle read failed (failing open): %s", exc)
            _safe_rollback(db)
            return 0

    def record_failure(self, db: Session, identifier: str) -> None:
        settings = get_settings()
        key = self._key(identifier)
        if not key or settings.login_max_failures <= 0:
            return
        try:
            now = datetime.now(timezone.utc)
            row = db.scalar(select(LoginFailure).where(LoginFailure.identifier == key))
            if row is None:
                db.add(LoginFailure(identifier=key, failure_count=1, first_failure_at=now, last_failure_at=now))
            else:
                first = row.first_failure_at
                if first.tzinfo is None:
                    first = first.replace(tzinfo=timezone.utc)
                if first < now - self._window():
                    # Previous window expired; start a fresh one.
                    row.failure_count = 1
                    row.first_failure_at = now
                else:
                    row.failure_count += 1
                row.last_failure_at = now
            db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Login throttle write failed (failing open): %s", exc)
            _safe_rollback(db)

    def reset(self, db: Session, identifier: str) -> None:
        key = self._key(identifier)
        if not key:
            return
        try:
            db.execute(delete(LoginFailure).where(LoginFailure.identifier == key))
            db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Login throttle reset failed: %s", exc)
            _safe_rollback(db)


login_throttle = LoginThrottle()
