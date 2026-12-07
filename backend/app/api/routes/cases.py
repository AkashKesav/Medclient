from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import get_current_user
from app.services.case_service import CaseService

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("")
def list_cases(_current_user=Depends(get_current_user)) -> list[dict[str, Any]]:
    # Auth required so only students/users access training content.
    return CaseService.list_cases()


@router.get("/{case_id}")
def get_case(case_id: str, _current_user=Depends(get_current_user)) -> dict[str, Any]:
    case = CaseService.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    # Hide ground truth diagnosis and hidden rubric clues from normal case fetch.
    return CaseService.public_case(case)
