"""Модели базы данных контекста К2."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Category(SQLModel, table=True):
    """Справочник категорий услуг."""

    __tablename__ = "categories"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    status: str = Field(default="active", index=True)


class Service(SQLModel, table=True):
    """Справочник услуг платформы."""

    __tablename__ = "services"

    id: Optional[int] = Field(default=None, primary_key=True)
    category_id: int = Field(index=True, foreign_key="categories.id")
    name: str = Field(index=True)
    base_price: int
    status: str = Field(default="active", index=True)
    updated_at: datetime = Field(default_factory=utcnow)


class ExecutorService(SQLModel, table=True):
    """Предложение услуги конкретного исполнителя."""

    __tablename__ = "executor_services"

    id: Optional[int] = Field(default=None, primary_key=True)
    executor_id: int = Field(index=True)
    service_id: int = Field(index=True, foreign_key="services.id")
    price: int
    description: str = ""
    is_public: bool = True
    status: str = Field(default="moderation", index=True)
    updated_at: datetime = Field(default_factory=utcnow)


class CategoryCreate(SQLModel):
    admin_id: int
    name: str = PydanticField(min_length=2, max_length=80)


class CategoryUpdate(SQLModel):
    admin_id: int
    name: Optional[str] = None
    status: Optional[Literal["active", "archive"]] = None


class CategoryRead(ReadModel):
    id: int
    name: str
    status: str


class ServiceCreate(SQLModel):
    admin_id: int
    category_id: int
    name: str = PydanticField(min_length=2, max_length=120)
    base_price: int = PydanticField(ge=0)


class ServiceUpdate(SQLModel):
    admin_id: int
    category_id: Optional[int] = None
    name: Optional[str] = None
    base_price: Optional[int] = PydanticField(default=None, ge=0)
    status: Optional[Literal["active", "archive"]] = None


class ServiceRead(ReadModel):
    id: int
    category_id: int
    name: str
    base_price: int
    status: str
    updated_at: datetime


class ExecutorServiceCreate(SQLModel):
    executor_id: int
    service_id: int
    price: int = PydanticField(ge=50)
    description: str = ""
    is_public: bool = True


class ExecutorServiceUpdate(SQLModel):
    executor_id: int
    price: Optional[int] = PydanticField(default=None, ge=50)
    description: Optional[str] = None
    is_public: Optional[bool] = None
    status: Optional[Literal["active", "archive"]] = None


class ExecutorServiceModerate(SQLModel):
    admin_id: int
    status: Literal["active", "archive"]


class ExecutorServiceRead(ReadModel):
    id: int
    executor_id: int
    service_id: int
    price: int
    description: str
    is_public: bool
    status: str
    updated_at: datetime


class OfferRead(SQLModel):
    id: int
    executor_id: int
    service_id: int
    service_name: str
    category_id: int
    category_name: str
    base_price: int
    price: int
    description: str
    is_public: bool
    status: str
