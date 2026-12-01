"""Базовые схемы ответов API."""

from sqlmodel import SQLModel
from pydantic import ConfigDict


class ReadModel(SQLModel):
    """Схема ответа, собираемая из ORM-объекта SQLModel."""

    model_config = ConfigDict(from_attributes=True)
