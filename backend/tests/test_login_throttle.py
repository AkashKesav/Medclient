import pytest

from app.core.config import get_settings
from app.core.throttle import LoginThrottle


@pytest.fixture
def throttle(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "login_max_failures", 3, raising=False)
    monkeypatch.setattr(settings, "login_lockout_seconds", 60, raising=False)
    t = LoginThrottle()
    yield t
    t.clear()


def test_no_lockout_below_threshold(throttle):
    throttle.record_failure("a@example.com")
    throttle.record_failure("a@example.com")
    assert throttle.retry_after("a@example.com") == 0


def test_locks_out_at_threshold(throttle):
    for _ in range(3):
        throttle.record_failure("a@example.com")
    wait = throttle.retry_after("a@example.com")
    assert wait > 0
    assert wait <= 61


def test_lockout_is_per_identifier(throttle):
    for _ in range(3):
        throttle.record_failure("a@example.com")
    assert throttle.retry_after("a@example.com") > 0
    assert throttle.retry_after("b@example.com") == 0


def test_successful_login_clears_failures(throttle):
    for _ in range(3):
        throttle.record_failure("a@example.com")
    assert throttle.retry_after("a@example.com") > 0
    throttle.reset("a@example.com")
    assert throttle.retry_after("a@example.com") == 0


def test_identifier_is_case_insensitive(throttle):
    for _ in range(3):
        throttle.record_failure("A@Example.com")
    assert throttle.retry_after("a@example.com") > 0


def test_disabled_when_threshold_zero(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "login_max_failures", 0, raising=False)
    t = LoginThrottle()
    for _ in range(10):
        t.record_failure("a@example.com")
    assert t.retry_after("a@example.com") == 0


def test_old_failures_expire(throttle, monkeypatch):
    import time as _time

    for _ in range(3):
        throttle.record_failure("a@example.com")
    assert throttle.retry_after("a@example.com") > 0
    # Pretend the lockout window has fully elapsed.
    real = _time.monotonic
    monkeypatch.setattr("app.core.throttle.time.monotonic", lambda: real() + 120)
    assert throttle.retry_after("a@example.com") == 0
