"""Проверки HTML-интерфейса на шаблонах Jinja2."""

from httpx import AsyncClient

FORM = {
    "title": "Jinja2 UI Workshop",
    "image": "",
    "description": "Практическая работа по шаблонам Jinja2 в FastAPI.",
    "tags": "python, jinja2, ui",
    "location": "Уфа",
}

SECOND_FORM = {
    "title": "MongoDB Workshop",
    "image": "",
    "description": "Практика моделирования документов и запросов к MongoDB.",
    "tags": "mongodb, database",
    "location": "Онлайн",
}


async def create_via_form(
    client: AsyncClient,
    payload: dict | None = None,
) -> str:
    """Создаёт событие через форму и возвращает его идентификатор."""
    response = await client.post(
        "/ui/events/new",
        data=payload or FORM,
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert "?created=1" in location
    return location.split("/ui/events/")[1].split("?")[0]


async def test_index_page_renders_empty_state(client: AsyncClient) -> None:
    response = await client.get("/ui")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Пока нет ни одного события" in response.text
    assert "Создать первое событие" in response.text


async def test_create_event_from_form(client: AsyncClient) -> None:
    event_id = await create_via_form(client)

    detail = await client.get(
        f"/ui/events/{event_id}",
        params={"created": "1"},
    )

    assert detail.status_code == 200
    assert FORM["title"] in detail.text
    assert "Событие создано" in detail.text
    assert "python" in detail.text
    assert "/static/covers/default.jpg" in detail.text


async def test_index_lists_created_event(client: AsyncClient) -> None:
    await create_via_form(client)

    response = await client.get("/ui")

    assert response.status_code == 200
    assert FORM["title"] in response.text
    assert "Всего событий: 1" in response.text


async def test_search_and_tag_filter(client: AsyncClient) -> None:
    await create_via_form(client)
    await create_via_form(client, SECOND_FORM)

    search = await client.get("/ui", params={"search": "MongoDB"})
    assert search.status_code == 200
    assert "MongoDB Workshop" in search.text
    assert "Jinja2 UI Workshop" not in search.text

    tag = await client.get("/ui", params={"tag": "jinja2"})
    assert tag.status_code == 200
    assert "Jinja2 UI Workshop" in tag.text
    assert "MongoDB Workshop" not in tag.text


async def test_edit_event_from_form(client: AsyncClient) -> None:
    event_id = await create_via_form(client)
    payload = {
        **FORM,
        "title": "Jinja2 UI Workshop 2",
        "location": "Онлайн",
    }

    response = await client.post(
        f"/ui/events/{event_id}/edit",
        data=payload,
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "?updated=1" in response.headers["location"]

    detail = await client.get(
        f"/ui/events/{event_id}",
        params={"updated": "1"},
    )
    assert detail.status_code == 200
    assert payload["title"] in detail.text
    assert "Онлайн" in detail.text
    assert "Изменения сохранены" in detail.text


async def test_delete_event_from_form(client: AsyncClient) -> None:
    event_id = await create_via_form(client)

    response = await client.post(
        f"/ui/events/{event_id}/delete",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "?deleted=1" in response.headers["location"]

    index = await client.get("/ui", params={"deleted": "1"})
    assert "Событие удалено" in index.text

    missing = await client.get(f"/ui/events/{event_id}")
    assert missing.status_code == 404
    assert "Страница не найдена" in missing.text


async def test_unknown_event_returns_html_404(client: AsyncClient) -> None:
    response = await client.get("/ui/events/not-an-id")

    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]
    assert "Страница не найдена" in response.text
    assert "К списку событий" in response.text


async def test_invalid_form_shows_translated_errors(client: AsyncClient) -> None:
    response = await client.post(
        "/ui/events/new",
        data={
            "title": "No",
            "image": "",
            "description": "short",
            "tags": "",
            "location": "X",
        },
    )

    assert response.status_code == 422
    assert "Минимум 3 символа." in response.text
    assert "Минимум 10 символов." in response.text
    assert "Минимум 2 символа." in response.text
    assert 'value="No"' in response.text


async def test_pagination_splits_events(client: AsyncClient) -> None:
    for index in range(7):
        response = await client.post(
            "/event/new",
            json={
                "title": f"Event {index}",
                "image": "/static/covers/default.jpg",
                "description": f"Описание события номер {index} для проверки.",
                "tags": ["test"],
                "location": "Онлайн",
            },
        )
        assert response.status_code == 201

    first_page = await client.get("/ui")
    second_page = await client.get("/ui", params={"page": 2})

    assert first_page.status_code == 200
    assert first_page.text.count('class="event-card"') == 6
    assert second_page.status_code == 200
    assert second_page.text.count('class="event-card"') == 1
    assert "Event 0" in second_page.text
