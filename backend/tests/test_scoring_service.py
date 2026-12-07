from app.services.scoring_service import EvaluatorResult, ScoringService


def test_parse_json_object_from_fenced_text():
    raw = """```json
    {"is_correct": true, "diagnosis_score": 90, "process_score": 80, "total_score": 86}
    ```"""
    parsed = ScoringService._parse_json_object(raw)
    assert parsed["is_correct"] is True
    assert parsed["diagnosis_score"] == 90


def test_parse_json_object_from_messy_text():
    messy = "Result:\n{ \"is_correct\": false, \"diagnosis_score\": 40, \"process_score\": 60, \"total_score\": 10, \"feedback\": \"ok\", \"rubric\": {}, \"strengths\": [], \"areas_for_improvement\": [] } trailing"
    parsed = ScoringService._parse_json_object(messy)
    assert parsed["process_score"] == 60
    assert parsed["is_correct"] is False


def test_evaluator_result_schema_and_weight_formula():
    result = EvaluatorResult.model_validate(
        {
            "is_correct": True,
            "diagnosis_score": 80,
            "process_score": 50,
            "total_score": 10,  # intentionally off; service enforces formula
            "feedback": "ok",
            "rubric": {"history_taking": {"score": 70, "max": 100, "comment": "decent"}},
            "strengths": ["good intro"],
            "areas_for_improvement": ["missed red flags"],
        }
    )
    diagnosis_weight = 0.6
    process_weight = 0.4
    enforced_total = ScoringService._clamp(
        result.diagnosis_score * diagnosis_weight + result.process_score * process_weight
    )
    assert enforced_total == 68.0
    assert result.rubric["history_taking"]["score"] == 70
