from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.attempt import DiagnosisAttempt
from app.models.chat import ChatSession, Message
from app.models.user import User
from app.services.case_service import CaseService
from app.services.llm_service import llm_service
from app.services.memory_service import MemoryService

logger = logging.getLogger(__name__)


class RubricCriterion(BaseModel):
    score: float = Field(default=0, ge=0, le=100)
    max: float = Field(default=100, ge=1, le=100)
    comment: str = ""


class EvaluatorResult(BaseModel):
    is_correct: bool = False
    diagnosis_score: float = Field(default=0, ge=0, le=100)
    process_score: float = Field(default=0, ge=0, le=100)
    total_score: float = Field(default=0, ge=0, le=100)
    feedback: str = ""
    rubric: dict[str, Any] = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    areas_for_improvement: list[str] = Field(default_factory=list)


class ScoringService:
    @staticmethod
    def _clamp(score: float) -> float:
        return max(0.0, min(100.0, float(score)))

    @staticmethod
    def _parse_json_object(text: str) -> dict[str, Any]:
        text = text.strip()
        # Handle fenced blocks
        if text.startswith("```"):
            text = text.strip("`")
            # remove optional language label like json
            lines = text.splitlines()
            if lines and lines[0].strip().lower() in {"json", ""}:
                text = "\n".join(lines[1:]).strip()
        try:
            return json.loads(text)
        except Exception:
            # Best-effort: extract first JSON object
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(text[start : end + 1])
            raise

    @staticmethod
    async def evaluate_and_record_attempt(
        db: Session,
        *,
        session: ChatSession,
        user: User,
        submitted_diagnosis: str,
    ) -> DiagnosisAttempt:
        settings = get_settings()
        case = CaseService.get_case(session.case_id) or {"case_id": session.case_id, "diagnosis": "Unknown"}
        case_context = CaseService.get_case_context_for_prompt(case)

        messages = list(
            db.scalars(
                select(Message).where(Message.session_id == session.id).order_by(Message.turn_index.asc(), Message.id.asc())
            ).all()
        )
        transcript = []
        question_count = 0
        for m in messages:
            if m.role == "student":
                speaker = "Student"
                question_count += 1
            elif m.role == "patient":
                speaker = "Patient"
            else:
                speaker = "System"
            transcript.append(f"{speaker}: {m.content}")

        # Retrieve learner memory for evaluation context (GraphRAG/memory insight)
        memory_items = await MemoryService.retrieve_student_memory(
            student_id=user.id,
            query=f"diagnosis attempt {submitted_diagnosis} case {case.get('title','')}",
            limit=settings.memory_top_k,
        )
        memory_summary = MemoryService.build_memory_context_summary(memory_items)

        prompt = f"""
You are an objective medical education evaluator. Score a student's diagnostic interview and final diagnosis.
Return JSON only (no markdown, no schema placeholders). Fill every field with actual values.

Required JSON shape (example values only):
{{
  "is_correct": true,
  "diagnosis_score": 85,
  "process_score": 72,
  "total_score": 80,
  "feedback": "Clear summary with specific strengths and improvements.",
  "rubric": {{
    "history_taking": {{"score": 75, "max": 100, "comment": "Covered key symptoms but missed timeline detail."}},
    "question_quality": {{"score": 70, "max": 100, "comment": "Mostly relevant questions."}},
    "clinical_reasoning": {{"score": 72, "max": 100, "comment": "Reasonable differential thinking."}},
    "communication_empathy": {{"score": 80, "max": 100, "comment": "Professional and clear."}},
    "efficiency_focus": {{"score": 68, "max": 100, "comment": "Some repetition."}},
    "diagnosis_accuracy": {{"score": 85, "max": 100, "comment": "Diagnosis matched the key findings."}}
  }},
  "strengths": ["Asked about key symptoms"],
  "areas_for_improvement": ["Screen red flags earlier"]
}}

Scoring guidance (dynamic, case-aware):
- Diagnosis is the MAJOR component but process matters.
- Give partial credit when reasoning/process is good but diagnosis is wrong.
- Give lower process credit when diagnosis is correct but questioning was poor, unsafe, unfocused, or lucky.
- Consider: relevance/coverage of questions, red-flag screening, sequencing, communication style, reasoning signals, and efficiency.
- Conversation length: {question_count} student messages. Penalize shotgun/unfocused very long questioning or too-short lucky guessing; reward focused appropriate depth.
- Use case ground truth and key findings/red flags/ideal questions.

WEIGHTS (must be respected): diagnosis_weight={settings.score_diagnosis_weight}, process_weight={settings.score_process_weight}.
Compute total_score = diagnosis_score*diagnosis_weight + process_score*process_weight.

CASE (ground truth / rubric context):
{json.dumps(case_context, ensure_ascii=False)}

LEARNER MEMORY INSIGHTS (Qdrant):
{memory_summary}

FULL TRANSCRIPT:
{chr(10).join(transcript) if transcript else "(no messages)"}

STUDENT SUBMITTED DIAGNOSIS:
{submitted_diagnosis}
""".strip()

        raw = await llm_service.generate(
            [
                {"role": "system", "content": "You are a strict but fair clinical education evaluator. Output valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=1200,
        )

        parsed: dict[str, Any] | None = None
        try:
            parsed = ScoringService._parse_json_object(raw)
        except Exception:
            # One repair attempt: ask model to convert to valid JSON only.
            try:
                repair_prompt = (
                    "Convert the following evaluator output into VALID JSON ONLY matching the required schema. "
                    "No markdown, no commentary.\n\nOUTPUT:\n" + raw[:6000]
                )
                repaired = await llm_service.generate(
                    [
                        {"role": "system", "content": "You output strict JSON only."},
                        {"role": "user", "content": repair_prompt},
                    ],
                    temperature=0.0,
                    max_tokens=1000,
                )
                parsed = ScoringService._parse_json_object(repaired)
            except Exception:
                logger.warning("Failed to parse/repair scoring JSON; using fallback. Raw: %s", raw[:500])
                parsed = None

        if parsed is None:
            result_model = EvaluatorResult(
                is_correct=False,
                diagnosis_score=0,
                process_score=0,
                total_score=0,
                feedback="Automatic evaluation failed to parse. Please review manually.",
                rubric={},
                strengths=[],
                areas_for_improvement=["Evaluator output was invalid; manual review required."],
            )
            raw_for_record = raw
        else:
            try:
                result_model = EvaluatorResult.model_validate(parsed)
                raw_for_record = None
            except ValidationError:
                logger.warning("Evaluator JSON failed schema validation; using fallback.")
                result_model = EvaluatorResult(
                    is_correct=bool(parsed.get("is_correct", False)),
                    diagnosis_score=ScoringService._clamp(float(parsed.get("diagnosis_score", 0) or 0)),
                    process_score=ScoringService._clamp(float(parsed.get("process_score", 0) or 0)),
                    total_score=0,
                    feedback=str(parsed.get("feedback") or "Automatic evaluation failed schema validation. Please review manually."),
                    rubric=parsed.get("rubric") if isinstance(parsed.get("rubric"), dict) else {},
                    strengths=parsed.get("strengths") if isinstance(parsed.get("strengths"), list) else [],
                    areas_for_improvement=parsed.get("areas_for_improvement") if isinstance(parsed.get("areas_for_improvement"), list) else [],
                )
                raw_for_record = raw

        diagnosis_score = ScoringService._clamp(result_model.diagnosis_score)
        process_score = ScoringService._clamp(result_model.process_score)
        # Enforce weight formula for consistency
        total_score = ScoringService._clamp(
            diagnosis_score * settings.score_diagnosis_weight + process_score * settings.score_process_weight
        )

        is_correct = bool(result_model.is_correct)
        feedback = str(result_model.feedback or "").strip() or "No feedback provided."
        rubric = result_model.rubric if isinstance(result_model.rubric, dict) else {}
        # Attach evaluator metadata useful for debugging/training
        rubric_payload = {
            "rubric": rubric,
            "strengths": result_model.strengths,
            "areas_for_improvement": result_model.areas_for_improvement,
            "question_count": question_count,
            "weights": {
                "diagnosis": settings.score_diagnosis_weight,
                "process": settings.score_process_weight,
            },
            "ground_truth_diagnosis": case_context.get("ground_truth_diagnosis"),
        }
        if raw_for_record:
            rubric_payload["raw_evaluator_output"] = raw_for_record[:4000]

        attempt = DiagnosisAttempt(
            session_id=session.id,
            user_id=user.id,
            case_id=session.case_id,
            submitted_diagnosis=submitted_diagnosis,
            is_correct=is_correct,
            diagnosis_score=diagnosis_score,
            process_score=process_score,
            total_score=total_score,
            rubric_json=rubric_payload,
            feedback=feedback,
        )
        db.add(attempt)

        session.status = "submitted"
        db.commit()
        db.refresh(attempt)

        await MemoryService.record_memory(
            student_id=user.id,
            session_id=session.id,
            case_id=session.case_id,
            kind="attempt_outcome",
            text=(
                f"Case: {case.get('title','')}. Submitted diagnosis: {submitted_diagnosis}. "
                f"Correct={is_correct}. Total={total_score}. Diagnosis={diagnosis_score}. Process={process_score}. "
                f"Feedback: {feedback[:500]}"
            ),
            score=total_score,
            tags=["diagnosis_attempt", "correct" if is_correct else "incorrect"],
            extra_payload={
                "is_correct": is_correct,
                "diagnosis_score": diagnosis_score,
                "process_score": process_score,
            },
        )

        return attempt
