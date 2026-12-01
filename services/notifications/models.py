"""Модели сервиса уведомлений."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Notification(SQLModel, table=True):
    """Отправленное уведомление пользователю."""

    __tablename__ = "notifications"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True)
    topic: str
    payload: str
    status: str = Field(default="sent", index=True)
    created_at: datetime = Field(default_factory=utcnow)
    sent_at: Optional[datetime] = Field(default_factory=utcnow)


class NotificationCreate(SQLModel):
    user_id: int
    topic: str
    payload: str


class NotificationRead(ReadModel):
    id: int
    user_id: int
    topic: str
    payload: str
    status: str
    created_at: datetime
    sent_at: Optional[datetime]
