from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_password_hash, verify_password
from app.db.dgraph import dgraph_store
from app.models.user import User
from app.schemas.auth import UserCreate


class AuthService:
    @staticmethod
    def get_by_email(db: Session, email: str) -> User | None:
        return db.scalar(select(User).where(User.email == email))

    @staticmethod
    def create_user(db: Session, payload: UserCreate) -> User:
        user = User(
            email=payload.email.lower().strip(),
            name=payload.name.strip(),
            # Never trust the request for privilege. Even though UserCreate now rejects
            # non-student roles, the assignment is hard-coded so any future schema change
            # cannot silently reintroduce self-assigned admin accounts.
            role="student",
            hashed_password=get_password_hash(payload.password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def authenticate(db: Session, email: str, password: str) -> User | None:
        user = AuthService.get_by_email(db, email.lower().strip())
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def sync_identity(user: User) -> dict:
        """Best-effort identity sync to Dgraph. Never raises."""
        try:
            return dgraph_store.upsert_user_identity(
                {
                    "user_id": user.id,
                    "email": user.email,
                    "name": user.name,
                    "role": user.role,
                    "created_at": user.created_at.isoformat() if user.created_at else "",
                }
            )
        except Exception:
            return {
                "ok": False,
                "status": "degraded",
                "message": "Signed in, but identity sync to Dgraph failed.",
            }
