"""Модульные проверки Pydantic-схем запросов."""

import pytest
from pydantic import ValidationError

from schemas.events import EventCreate, EventRead, EventUpdate
from schemas.users import UserCreate, UserSignIn

VALID_EVENT = {
    "title": "FastAPI Book Launch",
    "image": "https://linktomyimage.com/image.png",
    "description": "Обсуждение книги по FastAPI. Приходите со своей копией!",
    "tags": ["python", "fastapi"],
    "location": "Google Meet",
}


def test_event_create_accepts_valid_payload() -> None:
    event = EventCreate(**VALID_EVENT)

    assert event.title == VALID_EVENT["title"]
    assert event.tags == ["python", "fastapi"]


def test_event_tags_default_to_empty_list() -> None:
    payload = {key: value for key, value in VALID_EVENT.items() if key != "tags"}

    event = EventCreate(**payload)

    assert event.tags == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "ab"),
        ("title", "x" * 121),
        ("description", "short"),
        ("description", "x" * 2001),
        ("location", "x"),
        ("location", "x" * 201),
        ("image", ""),
        ("image", "x" * 501),
    ],
)
def test_event_create_rejects_out_of_range_fields(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        EventCreate(**{**VALID_EVENT, field: value})


def test_event_create_requires_all_fields() -> None:
    with pytest.raises(ValidationError) as error:
        EventCreate(title="FastAPI Book Launch")

    missing = {item["loc"][0] for item in error.value.errors()}
    assert missing == {"image", "description", "location"}


def test_event_update_allows_partial_payload() -> None:
    update = EventUpdate(location="Hybrid")

    assert update.model_dump(exclude_unset=True) == {"location": "Hybrid"}


def test_event_update_forbids_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        EventUpdate(author="unknown")


def test_event_update_rejects_short_title() -> None:
    with pytest.raises(ValidationError):
        EventUpdate(title="ab")


def test_event_read_has_timestamps() -> None:
    assert {"id", "created_at", "updated_at"} <= set(EventRead.model_fields)


def test_user_create_accepts_valid_payload() -> None:
    user = UserCreate(email="FastAPI@Packt.com", password="strong!!!")

    assert str(user.email) == "FastAPI@packt.com"


@pytest.mark.parametrize(
    "email",
    ["not-an-email", "user@", "@packt.com", ""],
)
def test_user_create_rejects_invalid_email(email: str) -> None:
    with pytest.raises(ValidationError):
        UserCreate(email=email, password="strong!!!")


@pytest.mark.parametrize("password", ["1234567", "x" * 129])
def test_user_create_rejects_out_of_range_password(password: str) -> None:
    with pytest.raises(ValidationError):
        UserCreate(email="fastapi@packt.com", password=password)


def test_user_signin_allows_short_password() -> None:
    signin = UserSignIn(email="fastapi@packt.com", password="1")

    assert signin.password == "1"
