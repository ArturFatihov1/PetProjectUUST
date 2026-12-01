"""Разбор HTML-форм и перевод ошибок Pydantic в сообщения интерфейса."""

import re

from pydantic import ValidationError

from schemas.events import EventCreate

TAG_SEPARATOR = re.compile(r"[,;\n]+")
AT_LEAST = re.compile(r"String should have at least (\d+) character")
AT_MOST = re.compile(r"String should have at most (\d+) character")
DEFAULT_IMAGE = "/static/covers/default.jpg"


def parse_tags(raw: str) -> list[str]:
    """Превращает строку «python, fastapi» в список уникальных тегов."""
    tags: list[str] = []
    for chunk in TAG_SEPARATOR.split(raw):
        tag = chunk.strip().lstrip("#").lower()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def form_values(
    title: str,
    image: str,
    description: str,
    tags: str,
    location: str,
) -> dict[str, str]:
    """Сохраняет введённые значения для повторного показа формы."""
    return {
        "title": title,
        "image": image,
        "description": description,
        "tags": tags,
        "location": location,
    }


def plural(number: int, one: str, few: str, many: str) -> str:
    """Выбирает форму существительного для числа."""
    number = abs(number) % 100
    if 11 <= number <= 19:
        return many
    number %= 10
    if number == 1:
        return one
    if 2 <= number <= 4:
        return few
    return many


def translate_error(message: str) -> str:
    """Переводит типовые сообщения Pydantic на русский язык."""
    if message == "Field required":
        return "Поле обязательно для заполнения."
    if message == "Input should be a valid string":
        return "Введите текстовое значение."

    match = AT_LEAST.search(message)
    if match:
        count = int(match.group(1))
        return f"Минимум {count} {plural(count, 'символ', 'символа', 'символов')}."

    match = AT_MOST.search(message)
    if match:
        count = int(match.group(1))
        return f"Максимум {count} {plural(count, 'символ', 'символа', 'символов')}."

    if message.startswith("Value error, "):
        return message.removeprefix("Value error, ")

    return message


def form_errors(error: ValidationError) -> dict[str, str]:
    """Собирает ошибки по именам полей формы."""
    errors: dict[str, str] = {}
    for item in error.errors():
        field = str(item["loc"][0]) if item["loc"] else "form"
        errors.setdefault(field, translate_error(item["msg"]))
    return errors


def validate_event_form(
    title: str,
    image: str,
    description: str,
    tags: str,
    location: str,
) -> tuple[dict[str, str], dict[str, str], EventCreate | None]:
    """Проверяет данные формы и возвращает значения, ошибки и схему."""
    values = form_values(title, image, description, tags, location)
    try:
        payload = EventCreate(
            title=title.strip(),
            image=image.strip() or DEFAULT_IMAGE,
            description=description.strip(),
            tags=parse_tags(tags),
            location=location.strip(),
        )
    except ValidationError as error:
        return values, form_errors(error), None
    return values, {}, payload
