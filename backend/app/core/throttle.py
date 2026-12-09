from __future__ import annotations

import time
from threading import Lock

from app.core.config import get_settings


class LoginThrottle:
    """In-process login failure counter to slow down online password guessing.

    Single-process scope is deliberate: this app runs as one uvicorn worker, and the
    goal is to make brute force impractical rather than to be a distributed limiter.
    Swap the backing store if the app is ever scaled to multiple workers.
    """

    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = {}
        self._lock = Lock()

    @staticmethod
    def _key(identifier: str) -> str:
        return (identifier or "").strip().lower()

    def _prune(self, key: str, now: float, window: int) -> list[float]:
        stamps = [t for t in self._failures.get(key, []) if now - t < window]
        if stamps:
            self._failures[key] = stamps
        else:
            self._failures.pop(key, None)
        return stamps

    def retry_after(self, identifier: str) -> int:
        """Seconds the caller must wait, or 0 when not locked out."""
        settings = get_settings()
        key = self._key(identifier)
        if not key or settings.login_max_failures <= 0:
            return 0
        with self._lock:
            now = time.monotonic()
            stamps = self._prune(key, now, settings.login_lockout_seconds)
            if len(stamps) < settings.login_max_failures:
                return 0
            # Locked out until the oldest failure falls out of the window.
            remaining = settings.login_lockout_seconds - (now - stamps[-settings.login_max_failures])
            return max(1, int(remaining) + 1)

    def record_failure(self, identifier: str) -> None:
        settings = get_settings()
        key = self._key(identifier)
        if not key or settings.login_max_failures <= 0:
            return
        with self._lock:
            now = time.monotonic()
            stamps = self._prune(key, now, settings.login_lockout_seconds)
            stamps.append(now)
            self._failures[key] = stamps

    def reset(self, identifier: str) -> None:
        with self._lock:
            self._failures.pop(self._key(identifier), None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_throttle = LoginThrottle()
