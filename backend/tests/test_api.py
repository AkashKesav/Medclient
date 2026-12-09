from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.db.postgres import get_db
from app.main import create_app
from app.models.chat import ChatSession, Message
from app.models.user import User


class FakeDB:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def make_user():
    return User(id=1, email="student@example.com", name="Test Student", role="student", hashed_password="x", created_at=datetime.now(timezone.utc))


def make_session():
    return ChatSession(id=10, user_id=1, case_id="case-chest-pain-001", status="active", created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))


def make_message(mid=100, session_id=10, role="student", content="hello", turn_index=1):
    return Message(id=mid, session_id=session_id, role=role, content=content, turn_index=turn_index, created_at=datetime.now(timezone.utc))


def build_client(monkeypatch, *, user=None):
    app = create_app()
    fake_db = FakeDB()

    def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    if user is not None:
        app.dependency_overrides[get_current_user] = lambda: user

    # Prevent startup side effects in tests
    monkeypatch.setattr("app.main.Base.metadata.create_all", lambda bind=None: None)
    monkeypatch.setattr("app.main.qdrant_store.connect", lambda: None)
    monkeypatch.setattr("app.main.dgraph_store.connect", lambda: None)
    monkeypatch.setattr("app.main.dgraph_store.close", lambda: None)
    return TestClient(app), fake_db


def test_health_endpoint(monkeypatch):
    client, _ = build_client(monkeypatch)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert "X-Request-ID" in resp.headers


def test_register_login_me_flow(monkeypatch):
    user = make_user()
    client, _ = build_client(monkeypatch, user=user)

    monkeypatch.setattr("app.api.routes.auth.AuthService.get_by_email", lambda db, email: None)
    monkeypatch.setattr("app.api.routes.auth.AuthService.create_user", lambda db, payload: user)
    monkeypatch.setattr("app.api.routes.auth.AuthService.sync_identity", lambda u: {"ok": True, "status": "ok", "message": "Identity synced to Dgraph."})
    reg = client.post("/api/v1/auth/register", json={"email": user.email, "name": user.name, "password": "secret123", "role": "student"})
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["user"]["email"] == user.email
    assert reg_body["identity_sync"] == "ok"
    assert "access_token" in reg_body

    monkeypatch.setattr("app.api.routes.auth.AuthService.authenticate", lambda db, email, password: user)
    login = client.post("/api/v1/auth/login", data={"username": user.email, "password": "secret123"})
    assert login.status_code == 200
    body = login.json()
    assert body["token_type"] == "bearer"
    assert "access_token" in body
    assert body["identity_sync"] == "ok"

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == 1


def test_cases_endpoints_hide_diagnosis(monkeypatch):
    user = make_user()
    client, _ = build_client(monkeypatch, user=user)

    monkeypatch.setattr("app.api.routes.cases.CaseService.list_cases", lambda: [{"case_id": "c1", "title": "Case 1"}])
    monkeypatch.setattr("app.api.routes.cases.CaseService.get_case", lambda case_id: {"case_id": case_id, "title": "Case 1", "diagnosis": "Secret"})

    listing = client.get("/api/v1/cases")
    assert listing.status_code == 200
    assert listing.json()[0]["case_id"] == "c1"

    detail = client.get("/api/v1/cases/c1")
    assert detail.status_code == 200
    data = detail.json()
    assert data["case_id"] == "c1"
    assert "diagnosis" not in data


def test_chat_message_and_diagnosis_endpoints(monkeypatch):
    user = make_user()
    session = make_session()
    client, _ = build_client(monkeypatch, user=user)

    monkeypatch.setattr("app.api.routes.chat.ChatService.get_session_for_user", lambda db, session_id, user: session)

    user_msg = make_message(101, role="student", content="When did it start?", turn_index=1)
    assistant_msg = make_message(102, role="patient", content="It started this morning.", turn_index=2)

    async def fake_handle(db, *, session, user, content):
        return user_msg, assistant_msg, [{"payload": {"kind": "attempt_outcome", "text": "prior"}}], {"case_id": session.case_id}, None

    monkeypatch.setattr("app.api.routes.chat.ChatService.handle_student_message", fake_handle)

    resp = client.post("/api/v1/chat/sessions/10/messages", json={"content": "When did it start?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["session_id"] == 10
    assert body["assistant_message"]["role"] == "patient"
    assert body["memory_context_used"][0]["payload"]["kind"] == "attempt_outcome"

    class FakeAttempt:
        def __init__(self):
            self.id = 5
            self.session_id = 10
            self.user_id = 1
            self.case_id = "case-chest-pain-001"
            self.submitted_diagnosis = "ACS"
            self.is_correct = True
            self.diagnosis_score = 90.0
            self.process_score = 75.0
            self.total_score = 84.0
            self.rubric_json = {"rubric": {}}
            self.feedback = "Good work"
            self.created_at = datetime.now(timezone.utc)

    async def fake_eval(db, *, session, user, submitted_diagnosis):
        return FakeAttempt()

    monkeypatch.setattr("app.api.routes.chat.ScoringService.evaluate_and_record_attempt", fake_eval)

    diag = client.post("/api/v1/chat/sessions/10/diagnosis", json={"diagnosis": "ACS"})
    assert diag.status_code == 200
    d = diag.json()
    assert d["total_score"] == 84.0
    assert d["diagnosis_score"] == 90.0
    assert d["process_score"] == 75.0
