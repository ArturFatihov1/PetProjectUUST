"""Проверки CRUD-маршрутов событий."""

from httpx import AsyncClient

EVENT = {
    "title": "FastAPI Book Launch",
    "image": "https://linktomyimage.com/image.png",
    "description": "Обсуждение книги по FastAPI. Приходите со своей копией!",
    "tags": ["python", "fastapi", "book"],
    "location": "Google Meet",
}

SECOND_EVENT = {
    "title": "SQLModel Workshop",
    "image": "https://linktomyimage.com/sqlmodel.png",
    "description": "Практическая мастерская по SQLModel и SQLite.",
    "tags": ["python", "sqlmodel"],
    "location": "Online",
}


async def create_event(client: AsyncClient, payload: dict | None = None) -> dict:
    response = await client.post("/event/new", json=payload or EVENT)
    assert response.status_code == 201
    return response.json()["event"]


async def test_create_event(client: AsyncClient) -> None:
    body = await create_event(client)

    assert body["title"] == EVENT["title"]
    assert body["tags"] == EVENT["tags"]
    assert body["id"]
    assert body["created_at"]


async def test_list_events_with_pagination_and_tag(client: AsyncClient) -> None:
    await create_event(client)
    await create_event(client, SECOND_EVENT)

    response = await client.get("/event/")
    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.headers["X-Total-Count"] == "2"

    page = await client.get("/event/", params={"limit": 1})
    assert len(page.json()) == 1

    filtered = await client.get("/event/", params={"tag": "sqlmodel"})
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["title"] == SECOND_EVENT["title"]


async def test_list_events_searches_by_title(client: AsyncClient) -> None:
    await create_event(client)
    await create_event(client, SECOND_EVENT)

    response = await client.get("/event/", params={"search": "sqlmodel"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == SECOND_EVENT["title"]
    assert response.headers["X-Total-Count"] == "1"


async def test_get_event_by_id(client: AsyncClient) -> None:
    created = await create_event(client)

    response = await client.get(f"/event/{created['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


async def test_get_missing_event_returns_404(client: AsyncClient) -> None:
    response = await client.get("/event/64b000000000000000000000")

    assert response.status_code == 404
    assert response.json()["detail"] == "Event with supplied ID does not exist"


async def test_update_event_keeps_other_fields(client: AsyncClient) -> None:
    created = await create_event(client)

    response = await client.put(
        f"/event/{created['id']}",
        json={"location": "Hybrid"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["location"] == "Hybrid"
    assert body["title"] == EVENT["title"]
    assert body["updated_at"] >= body["created_at"]


async def test_delete_event(client: AsyncClient) -> None:
    created = await create_event(client)

    response = await client.delete(f"/event/{created['id']}")
    assert response.status_code == 200
    assert response.json()["message"] == "Event deleted successfully"

    missing = await client.get(f"/event/{created['id']}")
    assert missing.status_code == 404


async def test_invalid_event_payload_returns_422(client: AsyncClient) -> None:
    response = await client.post("/event/new", json={"title": "No"})

    assert response.status_code == 422
