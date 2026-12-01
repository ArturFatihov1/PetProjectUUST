"""Модели базы данных контекста К6."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Ticket(SQLModel, table=True):
    """Обращение владельца в поддержку."""

    __tablename__ = "tickets"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    category: str = Field(index=True)
    author_id: int = Field(index=True)
    order_id: Optional[int] = Field(default=None, index=True)
    subject: str
    body: str
    status: str = Field(default="new", index=True)
    created_at: datetime = Field(default_factory=utcnow)
    due_at: datetime


class TicketAttachment(SQLModel, table=True):
    """Вложение обращения."""

    __tablename__ = "ticket_attachments"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_id: int = Field(index=True, foreign_key="tickets.id")
    file_name: str
    file_type: str
    file_ref: str
    size_bytes: int


class TicketMessage(SQLModel, table=True):
    """Сообщение в переписке по обращению."""

    __tablename__ = "ticket_messages"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_id: int = Field(index=True, foreign_key="tickets.id")
    author_id: int
    body: str
    created_at: datetime = Field(default_factory=utcnow)


class Decision(SQLModel, table=True):
    """Решение поддержки по обращению."""

    __tablename__ = "decisions"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_id: int = Field(index=True, foreign_key="tickets.id")
    type: str
    amount: int = 0
    comment: str = ""
    support_id: int
    created_at: datetime = Field(default_factory=utcnow)


class TicketCreate(SQLModel):
    category: Literal["refund", "dispute", "other"]
    author_id: int
    order_id: Optional[int] = None
    subject: str = PydanticField(min_length=3, max_length=150)
    body: str = PydanticField(min_length=5, max_length=4000)


class TicketRead(ReadModel):
    id: int
    code: str
    category: str
    author_id: int
    order_id: Optional[int]
    subject: str
    body: str
    status: str
    created_at: datetime
    due_at: datetime


class AttachmentRead(ReadModel):
    id: int
    ticket_id: int
    file_name: str
    file_type: str
    file_ref: str
    size_bytes: int


class MessageCreate(SQLModel):
    author_id: int
    body: str = PydanticField(min_length=1, max_length=4000)


class MessageRead(ReadModel):
    id: int
    ticket_id: int
    author_id: int
    body: str
    created_at: datetime


class DecisionCreate(SQLModel):
    support_id: int
    type: Literal["full_refund", "partial_refund", "rejection", "escalation"]
    amount: Optional[int] = None
    comment: str = ""


class DecisionRead(ReadModel):
    id: int
    ticket_id: int
    type: str
    amount: int
    comment: str
    support_id: int
    created_at: datetime


class TicketDetail(TicketRead):
    attachments: list[AttachmentRead] = PydanticField(default_factory=list)
    messages: list[MessageRead] = PydanticField(default_factory=list)
    decisions: list[DecisionRead] = PydanticField(default_factory=list)
