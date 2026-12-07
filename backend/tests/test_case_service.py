from app.services.case_service import CaseService


def test_list_cases_uses_fallback_and_hides_diagnosis(monkeypatch):
    monkeypatch.setattr("app.services.case_service.dgraph_store.list_cases", lambda: [])
    cases = CaseService.list_cases()
    assert len(cases) >= 2
    assert all("case_id" in c and "title" in c for c in cases)
    assert all("diagnosis" not in c for c in cases)


def test_get_case_returns_fallback_case(monkeypatch):
    monkeypatch.setattr("app.services.case_service.dgraph_store.get_case", lambda case_id: None)
    case = CaseService.get_case("case-chest-pain-001")
    assert case is not None
    assert case["case_id"] == "case-chest-pain-001"
    assert "diagnosis" in case
