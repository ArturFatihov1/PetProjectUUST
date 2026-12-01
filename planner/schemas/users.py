"""Pydantic-схемы запросов и ответов для пользователей."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from models.users import User


class UserCreate(BaseModel):
    """Тело запроса на регистрацию пользователя."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "fastapi@packt.com",
                "password": "strong!!!",
            }
        }
    )


class UserSignIn(BaseModel):
    """Тело запроса на вход в систему."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "fastapi@packt.com",
                "password": "strong!!!",
            }
        }
    )


class UserRead(BaseModel):
    """Профиль пользователя в ответе API без хеша пароля."""

    id: str
    email: EmailStr
    created_at: datetime
    event_count: int = 0

    @classmethod
    def from_document(cls, user: User) -> "UserRead":
        """Преобразует документ Beanie в схему ответа."""
        return cls(
            id=str(user.id),
            email=user.email,
            created_at=user.created_at,
            event_count=len(user.events or []),
        )


class UserRegistered(BaseModel):
    """Ответ на успешную регистрацию."""

    message: str = "User created successfully"
    user: UserRead
