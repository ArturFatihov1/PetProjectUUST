"""Модели базы данных контекста К4."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Payment(SQLModel, table=True):
    """Платёж по заказу."""

    __tablename__ = "payments"

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(index=True)
    payer_id: int = Field(index=True)
    card_mask: str
    amount: int
    status: str = Field(default="created", index=True)
    gateway_txn_id: Optional[str] = None
    failure_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)


class Refund(SQLModel, table=True):
    """Возврат средств по решению поддержки."""

    __tablename__ = "refunds"

    id: Optional[int] = Field(default=None, primary_key=True)
    payment_id: int = Field(index=True, foreign_key="payments.id")
    order_id: int = Field(index=True)
    ticket_id: Optional[int] = Field(default=None, index=True)
    type: str
    amount: int
    reason: str
    status: str = Field(default="executed", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class Withdrawal(SQLModel, table=True):
    """Заявка исполнителя на вывод средств."""

    __tablename__ = "withdrawals"

    id: Optional[int] = Field(default=None, primary_key=True)
    executor_id: int = Field(index=True)
    amount: int
    status: str = Field(default="created", index=True)
    created_at: datetime = Field(default_factory=utcnow)
    completed_at: Optional[datetime] = None


class BalanceTransaction(SQLModel, table=True):
    """Операция на балансе исполнителя."""

    __tablename__ = "balance_transactions"

    id: Optional[int] = Field(default=None, primary_key=True)
    executor_id: int = Field(index=True)
    order_id: Optional[int] = Field(default=None, index=True)
    type: str
    amount: int
    created_at: datetime = Field(default_factory=utcnow)


class PaymentCreate(SQLModel):
    order_id: int
    payer_id: int
    card_number: str = PydanticField(min_length=16, max_length=19)
    expiry: str = PydanticField(pattern=r"^\d{2}/\d{2}$")
    cvv: str = PydanticField(min_length=3, max_length=3)
    simulate_failure: bool = False


class PaymentRead(ReadModel):
    id: int
    order_id: int
    payer_id: int
    card_mask: str
    amount: int
    status: str
    gateway_txn_id: Optional[str]
    failure_reason: Optional[str]
    created_at: datetime


class RefundCreate(SQLModel):
    order_id: int
    ticket_id: Optional[int] = None
    type: Literal["full", "partial"]
    amount: Optional[int] = None
    reason: str


class RefundRead(ReadModel):
    id: int
    payment_id: int
    order_id: int
    ticket_id: Optional[int]
    type: str
    amount: int
    reason: str
    status: str
    created_at: datetime


class WithdrawalCreate(SQLModel):
    executor_id: int
    amount: int = PydanticField(ge=500)


class WithdrawalRead(ReadModel):
    id: int
    executor_id: int
    amount: int
    status: str
    created_at: datetime
    completed_at: Optional[datetime]


class BalanceCredit(SQLModel):
    executor_id: int
    order_id: Optional[int] = None
    amount: int = PydanticField(gt=0)


class BalanceTransactionRead(ReadModel):
    id: int
    executor_id: int
    order_id: Optional[int]
    type: str
    amount: int
    created_at: datetime


class BalanceRead(SQLModel):
    executor_id: int
    available: int
    accrued: int
    withdrawn: int
    transactions: list[BalanceTransactionRead]
