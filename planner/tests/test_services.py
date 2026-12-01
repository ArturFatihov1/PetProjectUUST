"""Интеграционные проверки сервисного слоя вместе с репозиториями."""

from datetime import timezone

import pytest
from beanie import PydanticObjectId

from core.exceptions import ConflictError, NotFoundError, UnauthorizedError
from database.repositories.events import EventRepository
from database.repositories.users import UserRepository
from schemas.events import EventCreate, EventUpdate
from schemas.users import UserCreate, UserSignIn
from services.events import EventService
from services.users import UserService

PAYLOAD = EventCreate(
    title="FastAPI Book Launch",
    image="https://linktomyimage.com/image.png",
    description="Обсуждение книги по FastAPI. Приходите со своей копией!",
    tags=["python", "fastapi"],
    location="Google Meet",
)

USER = UserCreate(email="fastapi@packt.com", password="strong!!!")


def event_service() -> EventService:
    return EventService(EventRepository())


def user_service() -> UserService:
    return UserService(UserRepository())


async def test_create_event_builds_document_from_schema() -> None:
    service = event_service()

    event = await service.create_event(PAYLOAD)

    assert event.title == PAYLOAD.title
    assert event.tags == PAYLOAD.tags
    assert event.created_at is not None


async def test_get_event_raises_not_found() -> None:
    service = event_service()

    with pytest.raises(NotFoundError) as error:
        await service.get_event(PydanticObjectId())

    assert error.value.status_code == 404
    assert error.value.detail == "Event with supplied ID does not exist"


async def test_list_events_returns_page_and_total() -> None:
    service = event_service()
    await service.create_event(PAYLOAD)
    await service.create_event(
        PAYLOAD.model_copy(update={"title": "MongoDB Workshop"})
    )

    events, total = await service.list_events(skip=0, limit=1)

    assert len(events) == 1
    assert total == 2


async def test_update_event_keeps_unset_fields_and_timestamp() -> None:
    service = event_service()
    created = await service.create_event(PAYLOAD)

    updated = await service.update_event(created.id, EventUpdate(location="Hybrid"))

    assert updated.location == "Hybrid"
    assert updated.title == PAYLOAD.title
    assert updated.description == PAYLOAD.description
    assert as_utc(updated.updated_at) >= as_utc(created.updated_at)


def as_utc(value):
    """Приводит время из MongoDB к часовому поясу UTC для сравнения."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def test_update_missing_event_raises_not_found() -> None:
    service = event_service()

    with pytest.raises(NotFoundError):
        await service.update_event(PydanticObjectId(), EventUpdate(location="Hybrid"))


async def test_delete_event_removes_document() -> None:
    service = event_service()
    created = await service.create_event(PAYLOAD)

    await service.delete_event(created.id)

    with pytest.raises(NotFoundError):
        await service.get_event(created.id)


async def test_register_normalizes_email_and_hashes_password() -> None:
    service = user_service()

    user = await service.register(
        UserCreate(email="FastAPI@Packt.com", password="strong!!!")
    )

    assert user.email == "fastapi@packt.com"
    assert user.password_hash.startswith("pbkdf2_sha256$")
    assert "strong!!!" not in user.password_hash


async def test_register_rejects_duplicate_email() -> None:
    service = user_service()
    await service.register(USER)

    with pytest.raises(ConflictError) as error:
        await service.register(UserCreate(email="FASTAPI@packt.com", password="another!!"))

    assert error.value.status_code == 409


async def test_authenticate_accepts_valid_credentials() -> None:
    service = user_service()
    await service.register(USER)

    user = await service.authenticate(UserSignIn(**USER.model_dump()))

    assert user.email == USER.email


async def test_authenticate_rejects_wrong_password() -> None:
    service = user_service()
    await service.register(USER)

    with pytest.raises(UnauthorizedError) as error:
        await service.authenticate(
            UserSignIn(email=USER.email, password="wrong-password")
        )

    assert error.value.status_code == 401
    assert error.value.detail == "Invalid email or password"


async def test_authenticate_rejects_unknown_email() -> None:
    service = user_service()

    with pytest.raises(UnauthorizedError):
        await service.authenticate(
            UserSignIn(email="unknown@packt.com", password="strong!!!")
        )
