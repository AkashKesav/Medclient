from app.services.case_generator_service import CaseGeneratorService as C
from app.services.scoring_service import EvaluatorResult, ScoringService

leaks = C.title_leaks_diagnosis


def test_title_naming_the_diagnosis_is_rejected():
    assert leaks("Community-acquired pneumonia in an older adult", "Community-acquired pneumonia") is True
    assert leaks("Acute COPD exacerbation in a former smoker", "Acute exacerbation of COPD") is True
    assert leaks("New-onset atrial fibrillation with rapid ventricular response",
                 "Atrial fibrillation with rapid ventricular response") is True


def test_presenting_complaint_titles_are_allowed():
    """Describing the presentation is the point; only naming the answer is a leak."""
    assert leaks("Fever and productive cough in an older adult", "Community-acquired pneumonia") is False
    assert leaks("Right lower quadrant abdominal pain in a young adult", "Acute appendicitis") is False
    assert leaks("Sudden focal neurologic deficit in an older adult", "Acute ischemic stroke") is False
    assert leaks("Recurrent severe headache with nausea", "Migraine without aura") is False


def test_patient_context_does_not_count_as_a_leak():
    # "known diabetic" and "urinary" are context, not the diagnosis.
    assert leaks("Vomiting and abdominal pain in a known diabetic", "Diabetic ketoacidosis") is False
    assert leaks("Burning urination and urinary frequency",
                 "Uncomplicated lower urinary tract infection (acute cystitis)") is False


def test_empty_inputs_are_not_flagged():
    assert leaks("", "Community-acquired pneumonia") is False
    assert leaks("Fever and cough", "") is False


# --- evaluator key normalization -------------------------------------------------

def test_alternative_key_names_are_mapped():
    """The evaluator often answers with its own schema; those fields must still be used."""
    parsed = {
        "score": 72,
        "diagnosis_match": True,
        "feedback": "The final diagnosis is correct, but the encounter is underdeveloped.",
        "breakdown": {"history_taking": {"score": 60, "max": 100}},
        "weaknesses": ["Screen red flags earlier"],
        "strengths": ["Clear opening question"],
    }
    out = ScoringService._normalize_evaluator_keys(parsed)
    assert out["total_score"] == 72
    assert out["diagnosis_score"] == 72
    assert out["process_score"] == 72
    assert out["feedback"].startswith("The final diagnosis")
    assert out["rubric"] == {"history_taking": {"score": 60, "max": 100}}
    assert out["areas_for_improvement"] == ["Screen red flags earlier"]
    assert out["strengths"] == ["Clear opening question"]


def test_canonical_payload_is_left_untouched():
    parsed = {
        "is_correct": True, "diagnosis_score": 90, "process_score": 70, "total_score": 82,
        "feedback": "ok", "rubric": {"history_taking": {"score": 70, "max": 100}},
        "strengths": [], "areas_for_improvement": [],
    }
    assert ScoringService._normalize_evaluator_keys(parsed) == parsed


def test_list_style_rubric_is_converted():
    parsed = {"rubric": [{"criterion": "history_taking", "score": 55}, {"name": "clinical_reasoning", "score": 40}],
              "feedback": "x"}
    out = ScoringService._normalize_evaluator_keys(parsed)
    assert out["rubric"]["history_taking"]["score"] == 55
    assert out["rubric"]["clinical_reasoning"]["score"] == 40


def test_normalized_alias_payload_is_substantive():
    """End-to-end: a differently-named but valid response must not become 'unavailable'."""
    parsed = {"score": 65, "feedback": "Reasonable history but no red-flag screen."}
    normalized = ScoringService._normalize_evaluator_keys(parsed)
    result = EvaluatorResult.model_validate(normalized)
    assert result.is_substantive() is True
    assert result.feedback.startswith("Reasonable history")
