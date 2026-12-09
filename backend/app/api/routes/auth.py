from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import create_access_token
from app.core.throttle import login_throttle
from app.db.postgres import get_db
from app.models.user import User
from app.schemas.auth import RegisterResponse, Token, UserCreate, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> RegisterResponse:
    existing = AuthService.get_by_email(db, payload.email)
    if existing:
        # Do not confirm that this address is registered: a 409 here is an account
        # enumeration oracle. Login already returns a generic message.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not create the account with those details. Try signing in instead.",
        )
    user = AuthService.create_user(db, payload)
    sync = AuthService.sync_identity(user)
    token = create_access_token(subject=user.id)
    return RegisterResponse(
        user=UserOut.model_validate(user),
        access_token=token,
        identity_sync=sync.get("status", "ok"),
        identity_sync_message=sync.get("message"),
    )


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    # OAuth2PasswordRequestForm uses `username`; we treat it as email.
    key = form_data.username
    retry_after = login_throttle.retry_after(db, key)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed sign-in attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = AuthService.authenticate(db, email=form_data.username, password=form_data.password)
    if not user:
        login_throttle.record_failure(db, key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_throttle.reset(db, key)
    sync = AuthService.sync_identity(user)
    token = create_access_token(subject=user.id)
    return Token(
        access_token=token,
        identity_sync=sync.get("status", "ok"),
        identity_sync_message=sync.get("message"),
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
