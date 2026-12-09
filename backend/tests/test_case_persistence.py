from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.postgres import Base
from app.models.generated_case import GeneratedCase  # noqa: F401 - register table
from app.services.case_service import CaseService, _GENERATED_CASE_CACHE


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(engine)
    _GENERATED_CASE_CACHE.clear()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        _GENERATED_CASE_CACHE.clear()


def test_unresolvable_case_returns_none_not_a_phantom(db):
    """A missing case must be reported, never replaced with a placeholder."""
    with patch.object(CaseService, "_load_persisted_case", return_value=None):
        assert CaseService.get_case("case-nope-xyz", db=db) is None


def test_generated_case_survives_process_restart(db):
    case = {
        "case_id": "case-rand-persist01",
        "title": "Pleuritic chest pain in a young adult",
        "diagnosis": "Community-acquired pneumonia",
        "symptoms": ["fever"],
    }
    CaseService.cache_case(case, db=db)

    # Simulate a restart: the process cache is empty again.
    _GENERATED_CASE_CACHE.clear()

    loaded = CaseService.get_case("case-rand-persist01", db=db)
    assert loaded is not None
    assert loaded["diagnosis"] == "Community-acquired pneumonia"


def test_same_generated_case_is_resolvable_after_dgraph_miss(db):
    case = {"case_id": "case-rand-dg01", "title": "DKA in a young adult", "diagnosis": "Diabetic ketoacidosis"}
    CaseService.persist_case(db, case)
    _GENERATED_CASE_CACHE.clear()

    with patch("app.services.case_service.dgraph_store.get_case", return_value=None):
        found = CaseService.get_case("case-rand-dg01", db=db)
    assert found is not None and found["diagnosis"] == "Diabetic ketoacidosis"


def test_persist_updates_existing_row(db):
    CaseService.persist_case(db, {"case_id": "case-rand-e1", "diagnosis": "First"})
    CaseService.persist_case(db, {"case_id": "case-rand-e1", "diagnosis": "Second"})
    row = db.query(GeneratedCase).filter_by(case_id="case-rand-e1").one()
    assert row.payload["diagnosis"] == "Second"


def test_get_cases_includes_persisted_cases(db):
    CaseService.persist_case(db, {"case_id": "case-rand-b1", "title": "A", "diagnosis": "X"})
    CaseService.persist_case(db, {"case_id": "case-rand-b2", "title": "B", "diagnosis": "Y"})
    _GENERATED_CASE_CACHE.clear()

    with patch("app.services.case_service.dgraph_store.get_cases", return_value=[]):
        resolved = CaseService.get_cases(["case-rand-b1", "case-rand-b2"], db=db)
    assert set(resolved) == {"case-rand-b1", "case-rand-b2"}
