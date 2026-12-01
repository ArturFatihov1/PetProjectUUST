"""Модели базы данных контекста К3."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Optional

from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Order(SQLModel, table=True):
    """Заказ на услугу по уходу за питомцем."""

    __tablename__ = "orders"

    id: Optional[int] = Field(default=None, primary_key=True)
    number: int = Field(index=True, unique=True)
    owner_id: int = Field(index=True)
    executor_id: Optional[int] = Field(default=None, index=True)
    service_id: int
    executor_service_id: Optional[int] = Field(default=None, index=True)
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str
    comment: str = ""
    price: int
    fee: int = 50
    total: int
    status: str = Field(default="created", index=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class OrderStatusHistory(SQLModel, table=True):
    """История переходов статуса заказа."""

    __tablename__ = "order_status_history"

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(index=True, foreign_key="orders.id")
    from_status: Optional[str] = None
    to_status: str
    changed_by: int
    changed_at: datetime = Field(default_factory=utcnow)


class OrderDraft(SQLModel, table=True):
    """Черновик оформляемого заказа."""

    __tablename__ = "order_drafts"

    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(index=True)
    service_id: int
    executor_service_id: Optional[int] = None
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str
    comment: str = ""
    updated_at: datetime = Field(default_factory=utcnow)


class OrderCreate(SQLModel):
    owner_id: int
    executor_service_id: int
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str = PydanticField(min_length=5, max_length=250)
    comment: str = ""


class OrderRead(ReadModel):
    id: int
    number: int
    owner_id: int
    executor_id: Optional[int]
    service_id: int
    executor_service_id: Optional[int]
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str
    comment: str
    price: int
    fee: int
    total: int
    status: str
    created_at: datetime
    updated_at: datetime


class HistoryRead(ReadModel):
    id: int
    order_id: int
    from_status: Optional[str]
    to_status: str
    changed_by: int
    changed_at: datetime


class OrderDetail(OrderRead):
    history: list[HistoryRead] = PydanticField(default_factory=list)


class OrderPaid(SQLModel):
    payer_id: int
    payment_id: Optional[int] = None


class OrderAccept(SQLModel):
    executor_id: int


class OrderComplete(SQLModel):
    executor_id: int


class OrderCancel(SQLModel):
    actor_id: int
    reason: str = ""


class DraftCreate(SQLModel):
    owner_id: int
    executor_service_id: int
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str = ""
    comment: str = ""


class DraftRead(ReadModel):
    id: int
    owner_id: int
    service_id: int
    executor_service_id: Optional[int]
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str
    comment: str
    updated_at: datetime
