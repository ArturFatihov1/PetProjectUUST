"""Pydantic-схемы запросов и ответов для событий."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from models.events import Event


class EventBase(BaseModel):
    """Общие поля события, используемые при создании и чтении."""

    title: str = Field(min_length=3, max_length=120)
    image: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=10, max_length=2000)
    tags: list[str] = Field(default_factory=list)
    location: str = Field(min_length=2, max_length=200)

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


class EventCreate(EventBase):
    """Тело запроса на создание события."""


class EventUpdate(BaseModel):
    """Тело запроса на частичное обновление события."""

    title: str | None = Field(default=None, min_length=3, max_length=120)
    image: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    tags: list[str] | None = None
    location: str | None = Field(default=None, min_length=2, max_length=200)

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"location": "Hybrid"}},
    )


class EventRead(EventBase):
    """Событие в ответе API."""

    id: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_document(cls, event: Event) -> "EventRead":
        """Преобразует документ Beanie в схему ответа."""
        return cls(
            id=str(event.id),
            title=event.title,
            image=event.image,
            description=event.description,
            tags=event.tags,
            location=event.location,
            created_at=event.created_at,
            updated_at=event.updated_at,
        )


class EventCreated(BaseModel):
    """Ответ на успешное создание события."""

    message: str = "Event created successfully"
    event: EventRead
