import pytest

from app.schemas.auth import UserCreate
from app.services.auth_service import AuthService


def test_register_rejects_admin_role():
    """Public self-registration must not let a caller choose an admin role."""
    with pytest.raises(Exception):
        UserCreate(email="x@example.com", name="X", password="secret123", role="admin")


def test_register_defaults_to_student():
    payload = UserCreate(email="x@example.com", name="X", password="secret123")
    assert payload.role == "student"


def test_create_user_ignores_role_from_payload():
    """Defence in depth: even if the schema allowed it, the service forces student."""
    class Payload:
        email = "y@example.com"
        name = "Y"
        password = "secret123"
        role = "admin"

    class FakeDB:
        def add(self, obj):
            self.obj = obj

        def commit(self): pass

        def refresh(self, _obj): pass

    db = FakeDB()
    user = AuthService.create_user(db, Payload())
    assert user.role == "student"
