from app.services.scoring_service import ScoringService


def test_normalize_leaves_0_100_scores_untouched():
    parsed = {"is_correct": True, "diagnosis_score": 100, "process_score": 90, "total_score": 95,
              "rubric": {"history_taking": {"score": 80, "max": 100, "comment": "ok"}}}
    out = ScoringService._normalize_scores(parsed)
    assert out["diagnosis_score"] == 100
    assert out["process_score"] == 90
    assert out["rubric"]["history_taking"]["score"] == 80


def test_normalize_rescales_0_10_scale_when_correct():
    # Model answered "10 out of 10" for a correct diagnosis.
    parsed = {"is_correct": True, "diagnosis_score": 10, "process_score": 7, "total_score": 8,
              "rubric": {"history_taking": {"score": 7, "max": 10, "comment": "ok"}}}
    out = ScoringService._normalize_scores(parsed)
    assert out["diagnosis_score"] == 100
    assert out["process_score"] == 70
    assert out["total_score"] == 80
    assert out["rubric"]["history_taking"]["score"] == 70
    assert out["rubric"]["history_taking"]["max"] == 100


def test_normalize_does_not_inflate_genuine_low_score():
    # A wrong diagnosis scoring 9/100 must stay 9, not become 90.
    parsed = {"is_correct": False, "diagnosis_score": 9, "process_score": 8, "total_score": 6,
              "rubric": {"history_taking": {"score": 8, "max": 100, "comment": "weak"}}}
    out = ScoringService._normalize_scores(parsed)
    assert out["diagnosis_score"] == 9
    assert out["process_score"] == 8
    assert out["total_score"] == 6
    assert out["rubric"]["history_taking"]["score"] == 8


def test_normalize_rescales_0_1_scale():
    parsed = {"is_correct": True, "diagnosis_score": 1.0, "process_score": 0.8, "total_score": 0.9}
    out = ScoringService._normalize_scores(parsed)
    assert out["diagnosis_score"] == 100
    assert out["process_score"] == 80
    assert out["total_score"] == 90


def test_normalize_handles_missing_scores():
    assert ScoringService._normalize_scores({}) == {}
    out = ScoringService._normalize_scores({"feedback": "no numbers"})
    assert out["feedback"] == "no numbers"
