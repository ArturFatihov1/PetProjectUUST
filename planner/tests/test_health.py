"""Проверки системных маршрутов."""

from httpx import AsyncClient


async def test_app_info(client: AsyncClient) -> None:
    response = await client.get("/")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Planner"
    assert body["version"] == "4.0.0"
    assert body["docs"] == "/docs"


async def test_health_reports_mongodb(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["mongodb"] == "ok"
    assert body["database"] == "planner_test"
