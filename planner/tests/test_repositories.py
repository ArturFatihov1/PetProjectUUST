"""Интеграционные проверки репозитория событий на тестовой MongoDB."""

from beanie import PydanticObjectId

from database.repositories.events import EventRepository
from models.events import Event

PAYLOAD = {
    "title": "FastAPI Book Launch",
    "image": "https://linktomyimage.com/image.png",
    "description": "Обсуждение книги по FastAPI. Приходите со своей копией!",
    "tags": ["python", "fastapi"],
    "location": "Google Meet",
}


async def create_event(repository: EventRepository, **changes) -> Event:
    event = Event(**{**PAYLOAD, **changes})
    return await repository.create(event)


async def test_create_and_get_event() -> None:
    repository = EventRepository()

    created = await create_event(repository)
    found = await repository.get(created.id)

    assert found is not None
    assert found.id == created.id
    assert found.title == PAYLOAD["title"]
    assert found.tags == PAYLOAD["tags"]


async def test_get_missing_event_returns_none() -> None:
    repository = EventRepository()

    assert await repository.get(PydanticObjectId()) is None


async def test_list_sorts_by_creation_date_descending() -> None:
    repository = EventRepository()
    await create_event(repository, title="First event")
    await create_event(repository, title="Second event")

    events = await repository.list()

    assert [event.title for event in events] == ["Second event", "First event"]


async def test_list_respects_skip_and_limit() -> None:
    repository = EventRepository()
    for index in range(5):
        await create_event(repository, title=f"Event {index}")

    page = await repository.list(skip=2, limit=2)

    assert len(page) == 2
    assert await repository.count() == 5


async def test_count_and_filter_by_tag() -> None:
    repository = EventRepository()
    await create_event(repository)
    await create_event(
        repository,
        title="MongoDB Workshop",
        tags=["python", "mongodb"],
    )

    assert await repository.count() == 2
    assert await repository.count(tag="mongodb") == 1
    assert await repository.count(tag="unknown") == 0


async def test_search_is_case_insensitive_and_escapes_regex() -> None:
    repository = EventRepository()
    await create_event(repository)
    await create_event(repository, title="MongoDB Workshop")

    found = await repository.list(search="mongo")

    assert len(found) == 1
    assert found[0].title == "MongoDB Workshop"
    assert await repository.count(search="(.*") == 0


async def test_search_combines_with_tag() -> None:
    repository = EventRepository()
    await create_event(repository)
    await create_event(
        repository,
        title="MongoDB Workshop",
        tags=["python", "mongodb"],
    )

    found = await repository.list(tag="mongodb", search="Workshop")

    assert len(found) == 1
    assert found[0].title == "MongoDB Workshop"


async def test_update_applies_partial_changes() -> None:
    repository = EventRepository()
    created = await create_event(repository)

    updated = await repository.update(created, {"location": "Hybrid"})

    assert updated.location == "Hybrid"
    assert updated.title == PAYLOAD["title"]
    assert updated.tags == PAYLOAD["tags"]


async def test_update_with_empty_changes_returns_document() -> None:
    repository = EventRepository()
    created = await create_event(repository)

    updated = await repository.update(created, {})

    assert updated.id == created.id


async def test_delete_removes_document() -> None:
    repository = EventRepository()
    created = await create_event(repository)

    await repository.delete(created)

    assert await repository.get(created.id) is None
    assert await repository.count() == 0
