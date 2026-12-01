"""Модели базы данных контекста К1."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import EmailStr, Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class User(SQLModel, table=True):
    """Учётная запись пользователя."""

    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    password_hash: str
    role: str = Field(default="owner", index=True)
    full_name: str
    city: str
    status: str = Field(default="active", index=True)
    email_confirmed: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utcnow)


class AuthSession(SQLModel, table=True):
    """Серверная сессия входа: хранится только хеш токена доступа."""

    __tablename__ = "auth_sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    token_hash: str = Field(index=True, unique=True)
    created_at: datetime = Field(default_factory=utcnow)
    expires_at: datetime = Field(index=True)
    revoked_at: Optional[datetime] = None
    user_agent: str = Field(default="", max_length=300)


class Pet(SQLModel, table=True):
    """Карточка питомца владельца."""

    __tablename__ = "pets"

    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(index=True, foreign_key="users.id")
    name: str
    species: str
    notes: str = ""


class VerificationRequest(SQLModel, table=True):
    """Заявка исполнителя на проверку документов."""

    __tablename__ = "verification_requests"

    id: Optional[int] = Field(default=None, primary_key=True)
    executor_id: int = Field(index=True, foreign_key="users.id")
    document_type: str
    document_ref: str
    experience: str
    status: str = Field(default="pending", index=True)
    submitted_at: datetime = Field(default_factory=utcnow)
    decided_at: Optional[datetime] = None
    decided_by: Optional[int] = Field(default=None, foreign_key="users.id")
    rejection_reason: Optional[str] = None


class ModerationAction(SQLModel, table=True):
    """Предупреждение или блокировка учётной записи."""

    __tablename__ = "moderation_actions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    action: str
    reason: str
    admin_id: int = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=utcnow)


class UserCreate(SQLModel):
    email: EmailStr
    password: str = PydanticField(min_length=8)
    role: Literal["owner", "executor"] = "owner"
    full_name: str = PydanticField(min_length=2, max_length=120)
    city: str = PydanticField(min_length=2, max_length=80)


class UserRead(ReadModel):
    id: int
    email: EmailStr
    role: str
    full_name: str
    city: str
    status: str
    email_confirmed: bool
    created_at: datetime


class UserLogin(SQLModel):
    email: EmailStr
    password: str


class LoginResponse(SQLModel):
    message: str
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead


class EmailConfirm(SQLModel):
    code: str = PydanticField(min_length=4, max_length=4)


class PetCreate(SQLModel):
    name: str = PydanticField(min_length=1, max_length=60)
    species: str = PydanticField(min_length=2, max_length=60)
    notes: str = ""


class PetRead(ReadModel):
    id: int
    owner_id: int
    name: str
    species: str
    notes: str


class VerificationCreate(SQLModel):
    executor_id: int
    document_type: Literal["passport", "certificate"]
    document_ref: str
    experience: str


class VerificationRead(ReadModel):
    id: int
    executor_id: int
    document_type: str
    document_ref: str
    experience: str
    status: str
    submitted_at: datetime
    decided_at: Optional[datetime]
    decided_by: Optional[int]
    rejection_reason: Optional[str]


class VerificationStatusRead(SQLModel):
    executor_id: int
    status: str
    request_id: Optional[int] = None


class VerificationDecision(SQLModel):
    admin_id: int
    status: Literal["approved", "rejected"]
    rejection_reason: Optional[str] = None


class ModerationCreate(SQLModel):
    user_id: int
    action: Literal["warning", "block"]
    reason: str
    admin_id: int


class ModerationRead(ReadModel):
    id: int
    user_id: int
    action: str
    reason: str
    admin_id: int
    created_at: datetime
