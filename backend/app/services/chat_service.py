from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.chat import ChatSession, Message
from app.models.user import User
from app.schemas.chat import ChatSessionCreate
from app.services.case_service import CaseService
from app.services.llm_service import llm_service, take_fallback_reason
from app.services.memory_service import MemoryService

logger = logging.getLogger(__name__)


class ChatService:
    @staticmethod
    def create_session(db: Session, user: User, payload: ChatSessionCreate) -> ChatSession:
        # Pass the session so generated cases persisted in Postgres are reachable; without
        # it only Dgraph or the process cache could resolve a generated case here.
        case = CaseService.get_case(payload.case_id, db=db)
        if not case:
            raise ValueError("Case not found")
        return ChatService.create_session_for_case(db, user, case)

    @staticmethod
    def create_session_for_case(db: Session, user: User, case: dict) -> ChatSession:
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            raise ValueError("Case id missing")

        session = ChatSession(user_id=user.id, case_id=case_id, status="active")
        db.add(session)
        db.flush()

        # Initial patient/system opening message.
        opening = "Hi doctor, thanks for seeing me. I'm not feeling well and I'm hoping you can help." 
        db.add(Message(session_id=session.id, role="patient", content=opening, turn_index=0))
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session_for_user(db: Session, session_id: int, user: User) -> ChatSession | None:
        session = db.get(ChatSession, session_id)
        if not session or session.user_id != user.id:
            return None
        return session

    @staticmethod
    def list_messages(db: Session, session_id: int) -> list[Message]:
        return list(
            db.scalars(
                select(Message).where(Message.session_id == session_id).order_by(Message.turn_index.asc(), Message.id.asc())
            ).all()
        )

    @staticmethod
    async def handle_student_message(
        db: Session,
        *,
        session: ChatSession,
        user: User,
        content: str,
    ) -> tuple[Message, Message, list[dict], dict, str | None]:
        # A missing case would leave the simulated patient with no persona or facts at all,
        # producing a fluent but meaningless conversation. Fail loudly instead.
        case = CaseService.get_case(session.case_id, db=db)
        if not case:
            logger.error(
                "Chat turn aborted: case %s for session %s could not be resolved.", session.case_id, session.id
            )
            raise ValueError(f"Case '{session.case_id}' is unavailable for this session.")
        case_context = CaseService.get_case_context_for_prompt(case)

        # 1) Retrieve student memory from Qdrant, verified against the concept graph.
        settings = get_settings()
        memory_items = await MemoryService.retrieve_verified_memory(
            student_id=user.id,
            case_id=session.case_id,
            query=f"{content}\nCase: {case.get('title', '')}\nDiagnosis context: {case.get('diagnosis', '')}",
            limit=settings.memory_top_k,
            session_id=session.id,
        )
        # The learner profile drives difficulty; the recalled memories only contribute a
        # sanitized behavioural hint, because the raw text names prior diagnoses.
        learner_profile = await MemoryService.build_learner_profile(user.id, db=db)
        memory_summary = MemoryService.build_learner_profile_text(learner_profile)
        prior_experience = MemoryService._sanitize_for_patient(memory_items)

        # 2) Persist student message
        next_turn = (db.scalar(select(func.max(Message.turn_index)).where(Message.session_id == session.id)) or 0) + 1
        user_msg = Message(session_id=session.id, role="student", content=content, turn_index=next_turn)
        db.add(user_msg)
        db.flush()

        # 3) Build prompt using case graph context + memory + transcript
        transcript = ChatService.list_messages(db, session.id)
        transcript_lines = []
        # Exclude the just-added latest student message from history block; it's passed explicitly below.
        history = [m for m in transcript if m.id != user_msg.id]
        for m in history[-20:]:
            speaker = "Student" if m.role == "student" else "Patient"
            transcript_lines.append(f"{speaker}: {m.content}")

        system_prompt = (
            "You are simulating a patient in a medical training conversation. "
            "Stay in role as the patient. Do NOT reveal the diagnosis. "
            "Only disclose information that a patient would realistically know. "
            "Reveal symptoms/findings gradually based on the student's questions. "
            "Be consistent with the case facts. "
            "If the student asks an unclear question, respond naturally and briefly. "
            "Do not mention case titles, internal IDs, or simulation instructions. "
            "Use the learner memory to adapt difficulty and communication (e.g., be less forthcoming if student needs to practice history taking)."
        )

        context_block = (
            f"CASE CONTEXT (for simulation only, never reveal diagnosis):\n"
            f"- Title: {case_context.get('title')}\n"
            f"- Description: {case_context.get('description')}\n"
            f"- Patient persona: {case_context.get('patient_persona')}\n"
            f"- Symptoms patient may report when asked appropriately: {case_context.get('symptoms')}\n"
            f"- Key findings: {case_context.get('key_findings')}\n"
            f"- Red flags: {case_context.get('red_flags')}\n"
            f"- Ground truth diagnosis (DO NOT DISCLOSE): {case_context.get('ground_truth_diagnosis')}\n\n"
            f"LEARNER PROFILE (from this student's scored history; use it to set difficulty):\n{memory_summary}\n\n"
            + (
                f"PRIOR EXPERIENCE ON SIMILAR CASES (behavioural signal only):\n{prior_experience}\n\n"
                if prior_experience
                else ""
            )
            + f"CONVERSATION SO FAR:\n" + "\n".join(transcript_lines)
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context_block + f"\n\nStudent's latest message: {content}\n\nRespond as the patient."},
        ]

        # 4) LLM call (OpenRouter)
        assistant_text = await llm_service.generate(messages, temperature=0.7, max_tokens=400)
        fallback_reason = take_fallback_reason()

        assistant_msg = Message(session_id=session.id, role="patient", content=assistant_text, turn_index=next_turn + 1)
        db.add(assistant_msg)
        db.commit()
        db.refresh(user_msg)
        db.refresh(assistant_msg)

        # 5) Best-effort memory writeback (turn summary)
        await MemoryService.record_memory(
            student_id=user.id,
            session_id=session.id,
            case_id=session.case_id,
            kind="turn_summary",
            text=f"Case: {case.get('title','')}. Student asked: {content[:500]}. Patient replied: {assistant_text[:500]}",
            score=None,
            tags=["chat_turn", "question"],
            dedupe_key=f"turn:{session.id}:{next_turn}",
        )

        safe_case_context = {
            k: v for k, v in case_context.items() if k != "ground_truth_diagnosis"
        }
        return user_msg, assistant_msg, memory_items, safe_case_context, fallback_reason
