"""Модели базы данных контекста К5."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel

from shared.clock import utcnow
from shared.schemas import ReadModel


class Review(SQLModel, table=True):
    """Отзыв владельца о завершённом заказе."""

    __tablename__ = "reviews"

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(index=True, unique=True)
    author_id: int = Field(index=True)
    executor_id: int = Field(index=True)
    rating: int
    text: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class ExecutorRating(SQLModel, table=True):
    """Агрегированная оценка исполнителя."""

    __tablename__ = "executor_ratings"

    executor_id: int = Field(primary_key=True)
    avg_rating: float = 0.0
    review_count: int = 0
    updated_at: datetime = Field(default_factory=utcnow)


class ReviewCreate(SQLModel):
    order_id: int
    author_id: int
    rating: int = PydanticField(ge=1, le=5)
    text: str = ""


class ReviewRead(ReadModel):
    id: int
    order_id: int
    author_id: int
    executor_id: int
    rating: int
    text: str
    created_at: datetime


class RatingRead(ReadModel):
    executor_id: int
    avg_rating: float
    review_count: int
    updated_at: datetime
