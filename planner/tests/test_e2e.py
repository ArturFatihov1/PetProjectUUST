"""Сквозной сценарий: от регистрации до удаления события через API и UI."""

from httpx import AsyncClient

from models.users import User

USER = {"email": "e2e@packt.com", "password": "strong!!!"}

EVENT = {
    "title": "E2E Planner Meetup",
    "image": "/static/covers/default.jpg",
    "description": "Сквозной сценарий проверки комплекса компонентов Planner.",
    "tags": ["python", "e2e"],
    "location": "Уфа",
}


async def test_full_lifecycle(client: AsyncClient) -> None:
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "planner_test"

    signup = await client.post("/user/signup", json=USER)
    assert signup.status_code == 201
    assert signup.json()["user"]["email"] == USER["email"]
    assert "password_hash" not in signup.json()["user"]

    duplicate = await client.post("/user/signup", json=USER)
    assert duplicate.status_code == 409

    signin = await client.post("/user/signin", json=USER)
    assert signin.status_code == 200

    wrong = await client.post(
        "/user/signin",
        json={**USER, "password": "wrong-password"},
    )
    assert wrong.status_code == 401

    created = await client.post("/event/new", json=EVENT)
    assert created.status_code == 201
    event_id = created.json()["event"]["id"]

    found = await client.get("/event/", params={"search": "E2E Planner"})
    assert found.status_code == 200
    assert found.headers["X-Total-Count"] == "1"
    assert found.json()[0]["id"] == event_id

    detail = await client.get(f"/event/{event_id}")
    assert detail.status_code == 200
    assert detail.json()["location"] == EVENT["location"]

    updated = await client.put(f"/event/{event_id}", json={"location": "Онлайн"})
    assert updated.status_code == 200
    assert updated.json()["location"] == "Онлайн"
    assert updated.json()["title"] == EVENT["title"]

    index_page = await client.get("/ui", params={"search": "E2E Planner"})
    assert index_page.status_code == 200
    assert EVENT["title"] in index_page.text

    detail_page = await client.get(f"/ui/events/{event_id}")
    assert detail_page.status_code == 200
    assert "Онлайн" in detail_page.text

    edit_page = await client.get(f"/ui/events/{event_id}/edit")
    assert edit_page.status_code == 200
    assert EVENT["title"] in edit_page.text
    assert 'value="Онлайн"' in edit_page.text

    form = {
        **EVENT,
        "title": "E2E Planner Meetup Final",
        "tags": "python, e2e, final",
        "location": "Онлайн",
    }
    changed = await client.post(
        f"/ui/events/{event_id}/edit",
        data=form,
        follow_redirects=False,
    )
    assert changed.status_code == 303
    assert "?updated=1" in changed.headers["location"]

    after_edit = await client.get(f"/ui/events/{event_id}", params={"updated": "1"})
    assert "E2E Planner Meetup Final" in after_edit.text
    assert "Изменения сохранены" in after_edit.text

    deleted = await client.post(
        f"/ui/events/{event_id}/delete",
        follow_redirects=False,
    )
    assert deleted.status_code == 303
    assert "?deleted=1" in deleted.headers["location"]

    assert (await client.get(f"/event/{event_id}")).status_code == 404
    ui_missing = await client.get(f"/ui/events/{event_id}")
    assert ui_missing.status_code == 404
    assert "Страница не найдена" in ui_missing.text


async def test_password_is_stored_hashed(client: AsyncClient) -> None:
    await client.post("/user/signup", json=USER)

    stored = await User.find_one(User.email == USER["email"])

    assert stored is not None
    assert stored.password_hash.startswith("pbkdf2_sha256$")
    assert USER["password"] not in stored.password_hash
