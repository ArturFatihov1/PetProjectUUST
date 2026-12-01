"""Проверки регистрации и входа пользователей."""

from httpx import AsyncClient

USER = {
    "email": "fastapi@packt.com",
    "password": "strong!!!",
}


async def test_signup_returns_profile_without_password(client: AsyncClient) -> None:
    response = await client.post("/user/signup", json=USER)

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "User created successfully"
    assert body["user"]["email"] == USER["email"]
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


async def test_signup_duplicate_email_returns_409(client: AsyncClient) -> None:
    await client.post("/user/signup", json=USER)

    response = await client.post("/user/signup", json=USER)

    assert response.status_code == 409
    assert response.json()["detail"] == "User with email provided exists already."


async def test_signin_success(client: AsyncClient) -> None:
    await client.post("/user/signup", json=USER)

    response = await client.post("/user/signin", json=USER)

    assert response.status_code == 200
    assert response.json()["message"] == "User signed in successfully."


async def test_signin_email_is_case_insensitive(client: AsyncClient) -> None:
    await client.post("/user/signup", json={**USER, "email": "FastAPI@Packt.com"})

    response = await client.post("/user/signin", json=USER)

    assert response.status_code == 200


async def test_signin_wrong_password_returns_401(client: AsyncClient) -> None:
    await client.post("/user/signup", json=USER)

    response = await client.post(
        "/user/signin",
        json={**USER, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


async def test_signin_unknown_email_returns_401(client: AsyncClient) -> None:
    response = await client.post("/user/signin", json=USER)

    assert response.status_code == 401


async def test_short_password_returns_422(client: AsyncClient) -> None:
    response = await client.post(
        "/user/signup",
        json={"email": "short@packt.com", "password": "123"},
    )

    assert response.status_code == 422
