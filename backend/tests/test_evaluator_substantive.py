from app.services.scoring_service import EvaluatorResult, ScoringService


def test_hollow_result_is_not_substantive():
    """A truncated/hollow provider response must not be accepted as a real evaluation."""
    hollow = EvaluatorResult.model_validate({"is_correct": True, "diagnosis_score": 92})
    assert hollow.is_substantive() is False


def test_empty_result_is_not_substantive():
    assert EvaluatorResult.model_validate({}).is_substantive() is False


def test_feedback_alone_is_substantive():
    assert EvaluatorResult.model_validate({"feedback": "Good history taking."}).is_substantive() is True


def test_rubric_scores_alone_are_substantive():
    parsed = {"rubric": {"history_taking": {"score": 70, "max": 100, "comment": "ok"}}}
    assert EvaluatorResult.model_validate(parsed).is_substantive() is True


def test_deterministic_fallback_is_always_substantive():
    case = {"diagnosis": "Acute coronary syndrome", "ideal_questions": ["onset"], "red_flags": ["sweating"]}
    parsed = ScoringService._deterministic_fallback_result(
        case=case, submitted_diagnosis="Acute coronary syndrome", transcript=[], question_count=3
    )
    result = EvaluatorResult.model_validate(parsed)
    assert result.is_substantive() is True
    assert result.rubric
    assert result.feedback.strip()


def test_normalize_scores_rejects_hollow_without_crashing():
    # Must tolerate junk shapes rather than raising.
    assert ScoringService._normalize_scores({}) == {}
    assert ScoringService._normalize_scores({"diagnosis_score": "n/a"}) == {"diagnosis_score": "n/a"}
