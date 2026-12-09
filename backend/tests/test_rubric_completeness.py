from app.services.scoring_service import ScoringService

DIMENSIONS = ScoringService.RUBRIC_DIMENSIONS


def test_backfills_missing_rubric_dimensions():
    # The evaluator intermittently returns only 4 of the 6 dimensions.
    parsed = {
        "rubric": {
            "history_taking": {"score": 70, "max": 100, "comment": "ok"},
            "question_quality": {"score": 80, "max": 100, "comment": "ok"},
            "clinical_reasoning": {"score": 60, "max": 100, "comment": "ok"},
            "communication_empathy": {"score": 90, "max": 100, "comment": "ok"},
        }
    }
    out = ScoringService._ensure_rubric_dimensions(parsed, process_score=62.5)
    rubric = out["rubric"]
    assert set(rubric) == set(DIMENSIONS)
    assert rubric["history_taking"]["score"] == 70
    assert rubric["efficiency_focus"]["score"] == 62.5
    assert rubric["diagnosis_accuracy"]["score"] == 62.5
    assert "backfilled" in rubric["efficiency_focus"]["comment"].lower()


def test_leaves_complete_rubric_untouched():
    parsed = {"rubric": {d: {"score": 50, "max": 100, "comment": "x"} for d in DIMENSIONS}}
    out = ScoringService._ensure_rubric_dimensions(parsed, process_score=10)
    assert all(out["rubric"][d]["score"] == 50 for d in DIMENSIONS)
    assert all("backfilled" not in out["rubric"][d]["comment"].lower() for d in DIMENSIONS)


def test_creates_rubric_when_missing_entirely():
    out = ScoringService._ensure_rubric_dimensions({}, process_score=40)
    assert set(out["rubric"]) == set(DIMENSIONS)
    assert out["rubric"]["history_taking"]["score"] == 40


def test_replaces_non_dict_dimension():
    parsed = {"rubric": {"history_taking": 55}}
    out = ScoringService._ensure_rubric_dimensions(parsed, process_score=30)
    assert isinstance(out["rubric"]["history_taking"], dict)
    assert out["rubric"]["history_taking"]["score"] == 30
