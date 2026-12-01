"""Единое представление времени в базе данных."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Текущее время UTC с часовым поясом, как у полей SQLModel."""
    return datetime.now(timezone.utc)
