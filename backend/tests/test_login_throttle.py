import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.throttle import LoginThrottle
from app.db.postgres import Base
from app.models.login_failure import LoginFailure  # noqa: F401 - register table


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(engine)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def throttle(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "login_max_failures", 3, raising=False)
    monkeypatch.setattr(settings, "login_lockout_seconds", 60, raising=False)
    return LoginThrottle()


def test_no_lockout_below_threshold(db, throttle):
    throttle.record_failure(db, "a@example.com")
    throttle.record_failure(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") == 0


def test_locks_out_at_threshold(db, throttle):
    for _ in range(3):
        throttle.record_failure(db, "a@example.com")
    wait = throttle.retry_after(db, "a@example.com")
    assert wait > 0
    assert wait <= 61


def test_lockout_is_per_identifier(db, throttle):
    for _ in range(3):
        throttle.record_failure(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") > 0
    assert throttle.retry_after(db, "b@example.com") == 0


def test_successful_login_clears_failures(db, throttle):
    for _ in range(3):
        throttle.record_failure(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") > 0
    throttle.reset(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") == 0


def test_identifier_is_case_insensitive(db, throttle):
    for _ in range(3):
        throttle.record_failure(db, "A@Example.com")
    assert throttle.retry_after(db, "a@example.com") > 0


def test_disabled_when_threshold_zero(db, throttle, monkeypatch):
    monkeypatch.setattr(get_settings(), "login_max_failures", 0, raising=False)
    for _ in range(10):
        throttle.record_failure(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") == 0


def test_expired_window_clears_lockout(db, throttle):
    from datetime import datetime, timedelta, timezone

    for _ in range(3):
        throttle.record_failure(db, "a@example.com")
    assert throttle.retry_after(db, "a@example.com") > 0

    # Backdate the window so it has fully elapsed.
    row = db.query(LoginFailure).filter_by(identifier="a@example.com").one()
    row.first_failure_at = datetime.now(timezone.utc) - timedelta(seconds=600)
    db.commit()
    assert throttle.retry_after(db, "a@example.com") == 0


def test_counter_is_shared_across_instances(db, throttle):
    """Two workers are separate LoginThrottle objects but must see the same state."""
    other_worker = LoginThrottle()
    for _ in range(3):
        throttle.record_failure(db, "a@example.com")
    # The second instance reading the same database sees the lockout.
    assert other_worker.retry_after(db, "a@example.com") > 0


def test_fails_open_when_database_errors(db, throttle, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "scalar", boom)
    # Must not lock everyone out when the counter is unreadable.
    assert throttle.retry_after(db, "a@example.com") == 0
