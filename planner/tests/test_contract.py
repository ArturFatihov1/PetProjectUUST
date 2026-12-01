"""Проверки контракта API: схема OpenAPI, заголовки и формат ошибок."""

from httpx import AsyncClient

from main import app

PUBLIC_OPERATIONS = {
    ("/", "get"),
    ("/health", "get"),
    ("/event/", "get"),
    ("/event/{id}", "get"),
    ("/event/new", "post"),
    ("/event/{id}", "put"),
    ("/event/{id}", "delete"),
    ("/user/signup", "post"),
    ("/user/signin", "post"),
}

EVENT = {
    "title": "Contract Event",
    "image": "https://linktomyimage.com/image.png",
    "description": "Событие для проверки контракта API и формата ответов.",
    "tags": ["python"],
    "location": "Online",
}

USER = {"email": "contract@packt.com", "password": "strong!!!"}


def openapi() -> dict:
    return app.openapi()


def test_openapi_describes_all_public_operations() -> None:
    paths = openapi()["paths"]

    described = {
        (path, method)
        for path, operations in paths.items()
        for method in operations
    }

    assert PUBLIC_OPERATIONS <= described
    assert not [path for path in paths if path.startswith("/ui")]


def test_openapi_declares_response_codes() -> None:
    paths = openapi()["paths"]

    assert "201" in paths["/event/new"]["post"]["responses"]
    assert "422" in paths["/event/new"]["post"]["responses"]
    assert "404" in paths["/event/{id}"]["get"]["responses"]
    assert "404" in paths["/event/{id}"]["put"]["responses"]
    assert "404" in paths["/event/{id}"]["delete"]["responses"]

    signup = paths["/user/signup"]["post"]["responses"]
    assert {"201", "409", "422"} <= set(signup)
    assert "401" in paths["/user/signin"]["post"]["responses"]


def test_openapi_has_request_and_response_models() -> None:
    schemas = openapi()["components"]["schemas"]

    assert {"EventCreate", "EventUpdate", "EventRead", "UserCreate"} <= set(schemas)
    assert set(schemas["EventCreate"]["required"]) == {
        "title",
        "image",
        "description",
        "location",
    }


async def test_not_found_error_has_single_detail_field(client: AsyncClient) -> None:
    response = await client.get("/event/64b000000000000000000000")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"detail": "Event with supplied ID does not exist"}


async def test_conflict_error_has_single_detail_field(client: AsyncClient) -> None:
    await client.post("/user/signup", json=USER)

    response = await client.post("/user/signup", json=USER)

    assert response.status_code == 409
    assert set(response.json()) == {"detail"}


async def test_unauthorized_error_has_single_detail_field(client: AsyncClient) -> None:
    response = await client.post(
        "/user/signin",
        json={**USER, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


async def test_validation_error_has_structured_details(client: AsyncClient) -> None:
    response = await client.post("/event/new", json={"title": "No"})

    assert response.status_code == 422
    body = response.json()
    assert isinstance(body["detail"], list)
    assert body["detail"]
    for item in body["detail"]:
        assert {"loc", "msg", "type"} <= set(item)


async def test_invalid_object_id_returns_422(client: AsyncClient) -> None:
    response = await client.get("/event/not-an-id")

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "id"


async def test_list_sets_total_count_header(client: AsyncClient) -> None:
    await client.post("/event/new", json=EVENT)
    await client.post(
        "/event/new",
        json={**EVENT, "title": "Contract Event Two"},
    )

    response = await client.get("/event/", params={"limit": 1})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.headers["X-Total-Count"] == "2"


async def test_every_response_has_process_time_header(client: AsyncClient) -> None:
    for path in ("/", "/health", "/event/"):
        response = await client.get(path)

        assert "X-Process-Time-Ms" in response.headers
        assert float(response.headers["X-Process-Time-Ms"]) >= 0


async def test_query_parameters_are_validated(client: AsyncClient) -> None:
    assert (await client.get("/event/", params={"limit": 0})).status_code == 422
    assert (await client.get("/event/", params={"limit": 101})).status_code == 422
    assert (await client.get("/event/", params={"skip": -1})).status_code == 422
    assert (await client.get("/event/", params={"tag": "x" * 51})).status_code == 422
    assert (await client.get("/event/", params={"search": "x" * 121})).status_code == 422


async def test_response_schema_matches_model(client: AsyncClient) -> None:
    created = (await client.post("/event/new", json=EVENT)).json()["event"]
    response = await client.get(f"/event/{created['id']}")

    body = response.json()
    assert set(created) == {
        "id",
        "title",
        "image",
        "description",
        "tags",
        "location",
        "created_at",
        "updated_at",
    }
    assert body["id"] == created["id"]
    assert body["tags"] == ["python"]
