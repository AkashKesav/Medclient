from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    # Public self-registration must not be able to choose its own role: accepting
    # "admin" here let any anonymous caller create an admin account. Privileged roles
    # are assigned server-side, never from request input.
    role: str = Field(default="student", pattern="^(student)$")


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    identity_sync: str = "ok"
    identity_sync_message: str | None = None


class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RegisterResponse(BaseModel):
    user: UserOut
    access_token: str
    token_type: str = "bearer"
    identity_sync: str = "ok"
    identity_sync_message: str | None = None
