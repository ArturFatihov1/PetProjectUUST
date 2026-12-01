"""Модели сервиса журнала действий."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class AuditLog(SQLModel, table=True):
    """Событие журнала действий."""

    __tablename__ = "audit_log"

    id: Optional[int] = Field(default=None, primary_key=True)
    occurred_at: datetime = Field(default_factory=utcnow, index=True)
    actor_id: Optional[int] = Field(default=None, index=True)
    object_type: str
    object_id: Optional[int] = None
    description: str


class AuditCreate(SQLModel):
    actor_id: Optional[int] = None
    object_type: str
    object_id: Optional[int] = None
    description: str


class AuditRead(ReadModel):
    id: int
    occurred_at: datetime
    actor_id: Optional[int]
    object_type: str
    object_id: Optional[int]
    description: str
