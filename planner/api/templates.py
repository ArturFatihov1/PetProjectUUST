"""Настройка Jinja2: каталог шаблонов и пользовательские фильтры."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.trim_blocks = True
templates.env.lstrip_blocks = True


def format_datetime(value: Any, fmt: str = "%d.%m.%Y, %H:%M") -> str:
    """Форматирует дату для карточек и страницы события."""
    if not isinstance(value, datetime):
        return "нет данных"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime(fmt)


templates.env.filters["datefmt"] = format_datetime
