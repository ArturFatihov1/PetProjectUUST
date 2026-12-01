"""Схемы запросов шлюза."""

from __future__ import annotations

from datetime import date, time
from typing import Literal, Optional

from pydantic import Field as PydanticField
from sqlmodel import SQLModel


class RegisterRequest(SQLModel):
    email: str
    password: str = PydanticField(min_length=8)
    role: Literal["owner", "executor"] = "owner"
    full_name: str
    city: str


class LoginRequest(SQLModel):
    email: str
    password: str


class EmailCodeRequest(SQLModel):
    code: str


class PetRequest(SQLModel):
    name: str
    species: str
    notes: str = ""


class CategoryRequest(SQLModel):
    admin_id: int
    name: str


class ServiceRequest(SQLModel):
    admin_id: int
    category_id: int
    name: str
    base_price: int


class OfferRequest(SQLModel):
    executor_id: int
    service_id: int
    price: int
    description: str = ""
    is_public: bool = True


class OfferModerateRequest(SQLModel):
    admin_id: int
    status: Literal["active", "archive"]


class OrderCheckout(SQLModel):
    owner_id: int
    executor_service_id: int
    pet_id: int
    scheduled_date: date
    scheduled_time: time
    address: str
    comment: str = ""
    pay: bool = True
    card_number: str = "4242 4242 4242 4242"
    expiry: str = "12/29"
    cvv: str = "123"
    simulate_failure: bool = False


class PaymentRequest(SQLModel):
    payer_id: int
    card_number: str = "4242 4242 4242 4242"
    expiry: str = "12/29"
    cvv: str = "123"
    simulate_failure: bool = False


class AcceptRequest(SQLModel):
    executor_id: int


class CompleteRequest(SQLModel):
    executor_id: int


class CancelRequest(SQLModel):
    actor_id: int
    reason: str = ""


class ReviewRequest(SQLModel):
    order_id: int
    author_id: int
    rating: int = PydanticField(ge=1, le=5)
    text: str = ""


class TicketRequest(SQLModel):
    category: Literal["refund", "dispute", "other"]
    author_id: int
    order_id: Optional[int] = None
    subject: str
    body: str


class MessageRequest(SQLModel):
    author_id: int
    body: str


class DecisionRequest(SQLModel):
    support_id: int
    type: Literal["full_refund", "partial_refund", "rejection", "escalation"]
    amount: Optional[int] = None
    comment: str = ""


class WithdrawalRequest(SQLModel):
    executor_id: int
    amount: int = PydanticField(ge=500)


class RefundRequest(SQLModel):
    order_id: int
    ticket_id: Optional[int] = None
    type: Literal["full", "partial"]
    amount: Optional[int] = None
    reason: str


class VerificationRequest(SQLModel):
    executor_id: int
    document_type: Literal["passport", "certificate"]
    document_ref: str
    experience: str


class VerificationDecisionRequest(SQLModel):
    admin_id: int
    status: Literal["approved", "rejected"]
    rejection_reason: Optional[str] = None


class ModerationRequest(SQLModel):
    user_id: int
    action: Literal["warning", "block"]
    reason: str
    admin_id: int
