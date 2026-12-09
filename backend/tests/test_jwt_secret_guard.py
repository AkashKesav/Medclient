import importlib

import pytest

from app.core.config import Settings


def test_placeholder_secret_is_allowed_in_development(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me-in-production")
    assert Settings().jwt_secret_key == "change-me-in-production"


def test_placeholder_secret_is_rejected_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me-in-production")
    with pytest.raises(ValueError, match="placeholder"):
        Settings()


def test_empty_secret_is_rejected_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    with pytest.raises(ValueError):
        Settings()


def test_real_secret_is_accepted_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-real-long-random-secret-value-123456")
    assert Settings().jwt_secret_key.startswith("a-real")
