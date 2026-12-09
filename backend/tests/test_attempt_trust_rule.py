from app.services.scoring_service import ScoringService

check = ScoringService.attempt_is_model_scored


def test_model_scored_attempt_is_trusted():
    assert check({"rubric": {"history_taking": {"score": 70}}, "degraded": False}) is True
    assert check({"degraded": False}) is True


def test_degraded_attempt_is_not_trusted():
    assert check({"degraded": True, "score_source": "deterministic_fallback"}) is False


def test_heuristic_source_is_not_trusted_even_without_degraded():
    assert check({"score_source": "deterministic_fallback"}) is False


def test_pre_flag_rows_default_to_trusted():
    # Rows written before the flag existed have neither key.
    assert check({}) is True
    assert check({"question_count": 4}) is True


def test_non_dict_payload_defaults_to_trusted():
    assert check(None) is True
    assert check("oops") is True
