"""Документы коллекции users."""

from datetime import datetime
from typing import Optional

from beanie import Document, Link
from pydantic import ConfigDict, EmailStr, Field

from models.events import Event, utcnow


class User(Document):
    """Пользователь планировщика. Пароль хранится только в виде хеша."""

    email: EmailStr
    password_hash: str
    events: Optional[list[Link[Event]]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "fastapi@packt.com",
                "password_hash": "pbkdf2_sha256$120000$...$...",
                "events": [],
            }
        }
    )

    class Settings:
        name = "users"
        indexes = ["email"]
