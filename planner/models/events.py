"""Документы коллекции events."""

from datetime import datetime, timezone

from beanie import Document
from pydantic import ConfigDict, Field


def utcnow() -> datetime:
    """Возвращает текущее время в UTC с часовым поясом."""
    return datetime.now(timezone.utc)


class Event(Document):
    """Событие планировщика, хранимое в MongoDB."""

    title: str
    image: str
    description: str
    tags: list[str] = Field(default_factory=list)
    location: str
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "FastAPI Book Launch",
                "image": "https://linktomyimage.com/image.png",
                "description": "Обсуждение книги по FastAPI. Приходите со своей копией!",
                "tags": ["python", "fastapi", "book", "launch"],
                "location": "Google Meet",
            }
        }
    )

    class Settings:
        name = "events"
        indexes = ["title", "tags"]
