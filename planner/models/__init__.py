"""Пакет документов MongoDB (слой хранения)."""

from models.events import Event
from models.users import User

__all__ = ["Event", "User"]
