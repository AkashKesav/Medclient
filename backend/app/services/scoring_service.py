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
from app.services.llm_service import llm_service, take_fallback_reason, take_truncated
from app.services.memory_service import MemoryService

logger = logging.getLogger(__name__)


class RubricCriterion(BaseModel):
    score: float = Field(default=0, ge=0, le=100)
    max: float = Field(default=100, ge=1, le=100)
    comment: str = ""


class EvaluatorResult(BaseModel):
    """Validated evaluator output.

    Scores default to 0 so a partial-but-genuine response still validates, but a result
    with no substantive content must be rejected explicitly via `is_substantive`. Otherwise
    Pydantic's defaults silently manufacture a plausible-looking 0/100 attempt.
    """

    is_correct: bool = False
    diagnosis_score: float = Field(default=0, ge=0, le=100)
    process_score: float = Field(default=0, ge=0, le=100)
    total_score: float = Field(default=0, ge=0, le=100)
    feedback: str = ""
    rubric: dict[str, Any] = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    areas_for_improvement: list[str] = Field(default_factory=list)

    def is_substantive(self) -> bool:
        """True only when the evaluator actually said something.

        A truncated or hollow provider response can still be syntactically valid JSON —
        {"is_correct": true, "diagnosis_score": 92} parses fine — and would otherwise be
        accepted with every missing field defaulted. Treat "no feedback AND no rubric
        scores" as a failed evaluation.
        """
        has_feedback = bool(str(self.feedback or "").strip())
        has_rubric_scores = any(
            isinstance(v, dict) and isinstance(v.get("score"), (int, float))
            for v in (self.rubric or {}).values()
        )
        return has_feedback or has_rubric_scores


class ScoringService:
    RUBRIC_DIMENSIONS = (
        "history_taking",
        "question_quality",
        "clinical_reasoning",
        "communication_empathy",
        "efficiency_focus",
        "diagnosis_accuracy",
    )

    @staticmethod
    def attempt_is_model_scored(rubric_json: Any) -> bool:
        """True when an attempt's scores came from the model rather than a failed evaluation.

        Single source of truth so leaderboard, dashboard and analytics cannot drift: a
        synthesized or failed score must never be presented as a measured result.

        Rows written before the `score_source` flag existed are recognised by their failure
        feedback ("Automatic evaluation failed to parse", the generic fallback text), which is
        how the pre-flag fabricated attempts identify themselves.
        """
        if not isinstance(rubric_json, dict):
            return True  # pre-flag rows with no dict payload: assume model-scored
        if rubric_json.get("degraded") is True:
            return False
        if rubric_json.get("score_source") == "deterministic_fallback":
            return False
        feedback = str(rubric_json.get("feedback") or "").lower()
        if "automatic evaluation failed" in feedback or "automatic evaluator fallback" in feedback:
            return False
        return True

    # The evaluator is asked for a fixed schema but frequently answers with equivalent keys
    # ("score" instead of "diagnosis_score", "breakdown" instead of "rubric", ...). Every
    # missing field then defaulted to 0 and the attempt was reported as "evaluator
    # unavailable", which was misleading: the model worked, the field names did not match.
    _TOP_LEVEL_ALIASES = {
        "is_correct": ("is_correct", "correct", "diagnosis_correct", "diagnosiscorrect", "correct_diagnosis"),
        "diagnosis_score": ("diagnosis_score", "diagnosisscore", "diagnosis"),
        "process_score": ("process_score", "processscore", "process", "history_score"),
        "total_score": ("total_score", "totalscore", "score", "max_score", "overall_score", "final_score"),
        "feedback": ("feedback", "comment", "comments", "summary", "assessment", "explanation",
                     "evaluator_comment", "evaluatorcomment", "remarks", "rationale"),
        "rubric": ("rubric", "breakdown", "components", "criteria", "scores", "details"),
        "strengths": ("strengths", "strength", "positives", "what_went_well"),
        "areas_for_improvement": (
            "areas_for_improvement", "improvements", "weaknesses", "weakness",
            "recommendations", "suggestions", "areas_for_improvements", "suggested_improvements",
            "key_omissions",
        ),
    }

    @classmethod
    def _normalize_evaluator_keys(cls, parsed: dict[str, Any]) -> dict[str, Any]:
        """Map alternative key names onto the canonical evaluator schema."""
        if not isinstance(parsed, dict):
            return parsed
        # Already canonical? Leave untouched so a correct response is never reinterpreted.
        if "diagnosis_score" in parsed and "process_score" in parsed:
            return parsed

        normalized: dict[str, Any] = dict(parsed)
        for canonical, aliases in cls._TOP_LEVEL_ALIASES.items():
            if canonical in normalized:
                continue
            for alias in aliases:
                if alias in parsed and parsed[alias] not in (None, ""):
                    normalized[canonical] = parsed[alias]
                    break

        # A nested "score" without a rubric is still a usable diagnosis score.
        rubric = normalized.get("rubric")
        if isinstance(rubric, list):
            # [{criterion: ..., score: ...}] style
            mapped = {}
            for item in rubric:
                if isinstance(item, dict):
                    name = item.get("criterion") or item.get("name") or item.get("area")
                    if name and isinstance(item.get("score"), (int, float)):
                        mapped[str(name)] = {"score": item["score"], "max": item.get("max", 100), "comment": item.get("comment", "")}
            if mapped:
                normalized["rubric"] = mapped

        # Derive the two weighted inputs if only a total was supplied.
        total = normalized.get("total_score")
        if isinstance(total, (int, float)) and "diagnosis_score" not in normalized:
            normalized["diagnosis_score"] = total
        if isinstance(total, (int, float)) and "process_score" not in normalized:
            normalized["process_score"] = total
        return normalized

    @staticmethod
    def _ensure_rubric_dimensions(parsed: dict[str, Any], *, process_score: float) -> dict[str, Any]:
        """Fill in any rubric dimension the model omitted.

        The evaluator intermittently returns 4-5 of the 6 dimensions. Analytics averages per
        present dimension, so a partial rubric silently shifts the "weak areas" ranking. Missing
        dimensions are backfilled with the attempt's process score rather than dropped.
        """
        if not isinstance(parsed, dict):
            return parsed
        rubric = parsed.get("rubric")
        if not isinstance(rubric, dict):
            rubric = {}
            parsed["rubric"] = rubric
        for dim in ScoringService.RUBRIC_DIMENSIONS:
            if dim not in rubric or not isinstance(rubric.get(dim), dict):
                rubric[dim] = {
                    "score": round(process_score, 1),
                    "max": 100,
                    "comment": "Not reported by the evaluator; backfilled with the process score.",
                }
        return parsed

    @staticmethod
    def _normalize_scores(parsed: dict[str, Any]) -> dict[str, Any]:
        """Rescale scores a model reported on a 0-10 scale instead of 0-100.

        Some models answer `diagnosis_score: 10` meaning "10 out of 10". Clamping alone
        would turn a correct answer into a near-zero score, so rescale -- but only when
        that reading is corroborated, otherwise a genuinely poor attempt (9/100) would be
        inflated to 90. We require either an explicitly 0-10 rubric `max`, or a correct
        diagnosis sitting at/below 10 (which contradicts a 0-100 reading).
        """
        if not isinstance(parsed, dict):
            return parsed
        keys = ("diagnosis_score", "process_score", "total_score")
        values = [parsed[k] for k in keys if isinstance(parsed.get(k), (int, float))]
        if not values:
            return parsed
        peak = max(values)
        if peak <= 1.0:
            factor = 100.0
        elif peak <= 10.0:
            rubric = parsed.get("rubric")
            rubric_max = None
            if isinstance(rubric, dict):
                for criterion in rubric.values():
                    if isinstance(criterion, dict):
                        try:
                            rubric_max = max(rubric_max or 0, float(criterion.get("max") or 0))
                        except (TypeError, ValueError):
                            pass
            corroborated = bool(parsed.get("is_correct")) or (rubric_max is not None and 0 < rubric_max <= 10)
            if not corroborated:
                return parsed
            factor = 10.0
        else:
            return parsed

        for k in keys:
            if isinstance(parsed.get(k), (int, float)):
                parsed[k] = round(min(100.0, float(parsed[k]) * factor), 2)

        rubric = parsed.get("rubric")
        if isinstance(rubric, dict):
            for criterion in rubric.values():
                if not isinstance(criterion, dict):
                    continue
                score = criterion.get("score")
                if isinstance(score, (int, float)):
                    criterion["score"] = round(min(100.0, float(score) * factor), 2)
                criterion["max"] = 100
        return parsed

    @staticmethod
    def _deterministic_fallback_result(*, case: dict[str, Any], submitted_diagnosis: str, transcript: list[Any], question_count: int) -> dict[str, Any]:
        """Fallback when LLM evaluation fails: score deterministically so UX still works."""
        gt = str(case.get("diagnosis") or "").strip().lower()
        sub = (submitted_diagnosis or "").strip().lower()
        gt_tokens = {t for t in ''.join(ch.lower() if ch.isalnum() else ' ' for ch in gt).split() if len(t) > 3}
        sub_tokens = {t for t in ''.join(ch.lower() if ch.isalnum() else ' ' for ch in sub).split() if len(t) > 3}
        overlap = len(gt_tokens & sub_tokens)
        is_correct = bool(gt and sub and (gt == sub or overlap >= max(2, min(4, len(gt_tokens)//2 or 1)) or (gt in sub) or (sub in gt)))
        diagnosis_score = 90.0 if is_correct else (45.0 if overlap > 0 else 15.0)

        # process score from simple heuristics
        asked = " ".join((getattr(m,'content','') or '') for m in transcript if getattr(m,'role','') == 'student').lower()
        ideal = [str(x).lower() for x in (case.get('ideal_questions') or [])]
        red_flags = [str(x).lower() for x in (case.get('red_flags') or [])]
        hits = 0
        for q in ideal[:6]:
            keys = [w for w in ''.join(ch if ch.isalnum() else ' ' for ch in q).split() if len(w) > 3][:3]
            if keys and any(k in asked for k in keys):
                hits += 1
        red_hit = 0
        for rf in red_flags[:4]:
            keys = [w for w in ''.join(ch if ch.isalnum() else ' ' for ch in rf).split() if len(w) > 3][:2]
            if keys and any(k in asked for k in keys):
                red_hit += 1
        coverage = (hits / max(1, min(6, len(ideal) or 1)))
        red_cov = (red_hit / max(1, min(4, len(red_flags) or 1)))
        depth_bonus = min(question_count, 8) / 8.0
        efficiency_penalty = 0.15 if question_count > 18 else 0.0
        process_score = max(10.0, min(95.0, 25 + coverage*40 + red_cov*20 + depth_bonus*15 - efficiency_penalty*100))

        strengths=[]; improvements=[]
        if coverage >= 0.5: strengths.append("Covered several key history areas.")
        else: improvements.append("Ask more core history questions (onset, character, associated symptoms, risk factors).")
        if red_cov >= 0.25: strengths.append("Asked about some red-flag features.")
        else: improvements.append("Screen red flags earlier.")
        if question_count < 3: improvements.append("Gather more history before committing to a diagnosis.")
        if is_correct: strengths.append("Final diagnosis aligned with the key case findings.")
        else: improvements.append("Reconsider the differential diagnosis against the key findings.")

        rubric = {
            "history_taking": {"score": round(25 + coverage*60,1), "max": 100, "comment": "Heuristic fallback score."},
            "question_quality": {"score": round(30 + depth_bonus*50 - (10 if question_count>18 else 0),1), "max": 100, "comment": "Heuristic fallback score."},
            "clinical_reasoning": {"score": round(20 + overlap*10 + (30 if is_correct else 0),1), "max": 100, "comment": "Heuristic fallback score."},
            "communication_empathy": {"score": 65.0, "max": 100, "comment": "Not directly measurable in fallback mode."},
            "efficiency_focus": {"score": round(max(20, 80 - max(0,question_count-10)*3),1), "max": 100, "comment": "Heuristic fallback score."},
            "diagnosis_accuracy": {"score": round(diagnosis_score,1), "max": 100, "comment": "Compared against ground-truth diagnosis."},
        }
        total = diagnosis_score*0.6 + process_score*0.4
        feedback = ("Automatic evaluator fallback was used because the model response was unavailable/invalid. " 
                    + ("Diagnosis appears correct. " if is_correct else "Diagnosis appears incorrect or incomplete. ")
                    + "Focus on systematic history-taking and red-flag screening.")
        return {
            "is_correct": is_correct,
            "diagnosis_score": round(diagnosis_score,2),
            "process_score": round(process_score,2),
            "total_score": round(total,2),
            "feedback": feedback,
            "rubric": rubric,
            "strengths": strengths,
            "areas_for_improvement": improvements,
        }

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
    ) -> DiagnosisAttempt | None:
        settings = get_settings()
        # Refuse to score against a phantom case. The previous behaviour substituted
        # {"diagnosis": "Unknown"} and produced a confident score for a submission that was
        # never actually evaluated. Returning None lets the route report a clear error.
        case = CaseService.get_case(session.case_id, db=db)
        if not case or not str(case.get("diagnosis") or "").strip():
            logger.error(
                "Scoring aborted: case %s for session %s could not be resolved (Dgraph/cache/persist).",
                session.case_id,
                session.id,
            )
            return None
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

        # Retrieve learner memory for evaluation context, verified against the concept graph
        # so a memory from an unrelated case cannot sway the grade.
        memory_items = await MemoryService.retrieve_verified_memory(
            student_id=user.id,
            case_id=session.case_id,
            query=f"diagnosis attempt {submitted_diagnosis} case {case.get('title','')}",
            limit=settings.memory_top_k,
            session_id=session.id,
        )
        memory_summary = MemoryService.build_memory_context_summary(memory_items)

        prompt = f"""
You are an objective medical education evaluator. Score a student's diagnostic interview and final diagnosis.
Return JSON only (no markdown, no schema placeholders). Fill every field with actual values.

SCORING SCALE (strict): diagnosis_score, process_score and total_score are integers from 0 to 100
(100 = perfect). Every rubric criterion is also scored out of 100. Never use a 0-10 or 0-1 scale.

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
            temperature=0.1,
            max_tokens=2600,
            response_format={"type": "json_object"},
        )
        fallback_reason = take_fallback_reason()
        truncated = take_truncated()
        if truncated:
            logger.warning("Evaluator output hit max_tokens (incomplete JSON); retrying with a larger budget.")

        parsed: dict[str, Any] | None = None
        # A truncated response cannot be valid JSON, so don't waste a repair call on it:
        # re-ask with a bigger budget instead. This is the common failure with reasoning
        # models, which spend most of the budget before emitting the answer.
        if truncated:
            raw = await llm_service.generate(
                [
                    {"role": "system", "content": "You are a strict but fair clinical education evaluator. Output valid JSON only."},
                    {"role": "user", "content": prompt + "\n\nBe concise: short feedback, one short comment per rubric area."},
                ],
                temperature=0.1,
                max_tokens=5000,
                response_format={"type": "json_object"},
            )
            fallback_reason = take_fallback_reason() or fallback_reason
            truncated = take_truncated()

        try:
            parsed = ScoringService._parse_json_object(raw)
        except Exception:
            # A repair pass is only worth attempting when the output looks like truncated
            # JSON. If the model never emitted an opening brace there is nothing to repair.
            if "{" not in (raw or ""):
                logger.warning("Evaluator output had no JSON object at all; using deterministic fallback.")
                parsed = None
            else:
                try:
                    repair_prompt = (
                        "Convert the following evaluator output into VALID JSON ONLY matching the required schema. "
                        "Keep only what is present; do not invent scores that are missing. "
                        "No markdown, no commentary.\n\nOUTPUT:\n" + raw[:6000]
                    )
                    repaired = await llm_service.generate(
                        [
                            {"role": "system", "content": "You output strict JSON only."},
                            {"role": "user", "content": repair_prompt},
                        ],
                        temperature=0.0,
                        max_tokens=2600,
                        response_format={"type": "json_object"},
                    )
                    parsed = ScoringService._parse_json_object(repaired)
                except Exception:
                    logger.warning("Failed to parse/repair scoring JSON; using deterministic fallback. Raw: %s", raw[:500])
                    parsed = None

        raw_for_record = raw
        if parsed is None:
            parsed = ScoringService._deterministic_fallback_result(
                case=case,
                submitted_diagnosis=submitted_diagnosis,
                transcript=transcript,
                question_count=question_count,
            )
            fallback_reason = fallback_reason or "unparseable"

        # If the LLM service returned its generic fallback JSON, replace with deterministic case-aware scoring.
        fb = str((parsed or {}).get("feedback") or "")
        if isinstance(parsed, dict) and ("Automatic evaluation fallback" in fb or "Mock evaluation (no OPENROUTER_API_KEY configured)" in fb):
            parsed = ScoringService._deterministic_fallback_result(
                case=case,
                submitted_diagnosis=submitted_diagnosis,
                transcript=transcript,
                question_count=question_count,
            )

        try:
            parsed = ScoringService._normalize_evaluator_keys(parsed)
            parsed = ScoringService._normalize_scores(parsed)
            result_model = EvaluatorResult.model_validate(parsed)
        except ValidationError:
            logger.warning("Evaluator JSON failed schema validation; using deterministic fallback.")
            parsed2 = ScoringService._deterministic_fallback_result(
                case=case,
                submitted_diagnosis=submitted_diagnosis,
                transcript=transcript,
                question_count=question_count,
            )
            result_model = EvaluatorResult.model_validate(parsed2)

        # A syntactically valid but hollow response (truncated JSON, or a model that emitted
        # only a couple of keys) would otherwise be accepted with every missing field
        # defaulted to 0/"" — producing a plausible-looking attempt out of nothing.
        if not result_model.is_substantive():
            logger.warning(
                "Evaluator produced no usable content (truncated=%s); using deterministic fallback. Raw tail: %s",
                truncated,
                (raw or "")[-300:],
            )
            result_model = EvaluatorResult.model_validate(
                ScoringService._deterministic_fallback_result(
                    case=case,
                    submitted_diagnosis=submitted_diagnosis,
                    transcript=transcript,
                    question_count=question_count,
                )
            )
            fallback_reason = fallback_reason or "no_content"

        diagnosis_score = ScoringService._clamp(result_model.diagnosis_score)
        process_score = ScoringService._clamp(result_model.process_score)
        # Enforce weight formula for consistency
        total_score = ScoringService._clamp(
            diagnosis_score * settings.score_diagnosis_weight + process_score * settings.score_process_weight
        )

        is_correct = bool(result_model.is_correct)
        feedback = str(result_model.feedback or "").strip() or "No feedback provided."
        rubric = result_model.rubric if isinstance(result_model.rubric, dict) else {}
        rubric = ScoringService._ensure_rubric_dimensions({"rubric": rubric}, process_score=process_score)["rubric"]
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
            # True when the model output was unusable and scores came from local heuristics.
            "degraded": fallback_reason is not None or "Automatic evaluator fallback" in feedback,
            "score_source": "deterministic_fallback" if fallback_reason else "model",
            "evaluator_truncated": truncated,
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
            dedupe_key=f"attempt:{attempt.id}",
            extra_payload={
                "is_correct": is_correct,
                "diagnosis_score": diagnosis_score,
                "process_score": process_score,
                # Stored so the patient simulation can build an actionable learner profile
                # (level + weak areas + recurring feedback) instead of replaying transcripts.
                "rubric": {
                    "rubric": rubric,
                    "strengths": rubric_payload.get("strengths") or [],
                    "areas_for_improvement": rubric_payload.get("areas_for_improvement") or [],
                    # Consumers (learner profile, analytics) skip heuristic scores so a
                    # synthesized number is never treated as a measured result.
                    "score_source": rubric_payload.get("score_source"),
                    "degraded": rubric_payload.get("degraded"),
                },
            },
        )

        return attempt
