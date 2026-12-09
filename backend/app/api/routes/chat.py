from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.postgres import get_db
from app.models.attempt import DiagnosisAttempt
from app.models.user import User
from app.models.chat import ChatSession
from app.schemas.chat import (
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
    ChatTurnResponse,
    DiagnosisAttemptOut,
    DiagnosisSubmit,
    MessageCreate,
)
from app.schemas.dashboard import RandomSessionResponse, SessionHistoryItem
from app.services.case_generator_service import CaseGeneratorService
from app.services.case_service import CaseService
from app.services.chat_service import ChatService
from app.services.scoring_service import ScoringService

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions", response_model=ChatSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: ChatSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        session = ChatService.create_session(db, current_user, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    session.messages = ChatService.list_messages(db, session.id)  # type: ignore[attr-defined]
    return session


@router.post("/sessions/random", response_model=RandomSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_random_session(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Avoid repeating the same case back-to-back for this user.
    recent_case_ids = {
        row[0]
        for row in db.execute(
            select(ChatSession.case_id)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
            .limit(5)
        ).all()
    }
    recent_titles = {
        str(c.get("title"))
        for c in (CaseService.get_case(cid, db=db) for cid in recent_case_ids)
        if c and c.get("title")
    }

    case = None
    for _ in range(4):
        candidate = await CaseGeneratorService.generate_random_case(exclude_titles=recent_titles, db=db)
        cand_title = str(candidate.get('title','')).strip()
        if cand_title not in recent_titles:
            case = candidate
            break
        case = candidate
    session = ChatService.create_session_for_case(db, current_user, case)
    session.messages = ChatService.list_messages(db, session.id)  # type: ignore[attr-defined]
    return RandomSessionResponse(
        session=ChatSessionOut.model_validate(session).model_dump(),
        case=CaseService.public_case(case),
        entry_animation="hospital_room_vertical",
        case_source="generated",
    )


@router.get("/sessions", response_model=list[SessionHistoryItem])
def list_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        ).all()
    )
    items: list[SessionHistoryItem] = []
    cases_by_id = CaseService.get_cases([s.case_id for s in sessions], db=db)
    for s in sessions:
        case = cases_by_id.get(s.case_id) or {}
        latest_score = db.scalar(
            select(func.max(DiagnosisAttempt.total_score)).where(DiagnosisAttempt.session_id == s.id)
        )
        items.append(
            SessionHistoryItem(
                session_id=s.id,
                case_id=s.case_id,
                case_title=case.get("title"),
                status=s.status,
                created_at=s.created_at,
                updated_at=s.updated_at,
                latest_total_score=float(latest_score) if latest_score is not None else None,
            )
        )
    return items


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = ChatService.get_session_for_user(db, session_id, current_user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.messages = ChatService.list_messages(db, session.id)  # type: ignore[attr-defined]
    # Include the latest attempt so the score card survives a page reload.
    latest_attempt = db.scalar(
        select(DiagnosisAttempt)
        .where(DiagnosisAttempt.session_id == session.id)
        .order_by(DiagnosisAttempt.created_at.desc(), DiagnosisAttempt.id.desc())
    )
    detail = ChatSessionDetail.model_validate(session)
    detail.latest_attempt = (
        DiagnosisAttemptOut.model_validate(latest_attempt) if latest_attempt else None
    )
    return detail


@router.post("/sessions/{session_id}/messages", response_model=ChatTurnResponse)
async def send_message(
    session_id: int,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = ChatService.get_session_for_user(db, session_id, current_user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    try:
        user_msg, assistant_msg, memory_items, case_context, fallback_reason = await ChatService.handle_student_message(
            db, session=session, user=current_user, content=payload.content
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ChatTurnResponse(
        session_id=session.id,
        user_message=user_msg,
        assistant_message=assistant_msg,
        memory_context_used=memory_items,
        case_context_used=case_context,
        degraded=fallback_reason is not None,
        degraded_reason=fallback_reason,
    )


@router.post("/sessions/{session_id}/diagnosis", response_model=DiagnosisAttemptOut)
async def submit_diagnosis(
    session_id: int,
    payload: DiagnosisSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = ChatService.get_session_for_user(db, session_id, current_user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status == "submitted":
        raise HTTPException(status_code=400, detail="Diagnosis already submitted for this session")

    attempt = await ScoringService.evaluate_and_record_attempt(
        db,
        session=session,
        user=current_user,
        submitted_diagnosis=payload.diagnosis,
    )
    # 409 rather than 500: the session cannot be scored because its case is gone, which is
    # a state problem, not a server crash. Better than silently scoring against "Unknown".
    if attempt is None:
        raise HTTPException(status_code=409, detail="This session's case is no longer available; it cannot be scored.")
    return attempt
