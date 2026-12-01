"""Общие фикстуры тестов: тестовая база и HTTP-клиент."""

import os

os.environ["DATABASE_URL"] = "mongodb://127.0.0.1:27017/planner_test"
os.environ["DATABASE_NAME"] = "planner_test"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from core.config import get_settings
from database.connection import db
from main import app

settings = get_settings()


@pytest_asyncio.fixture(autouse=True)
async def mongo_connection():
    """Подключает приложение к отдельной тестовой базе и очищает её."""
    await db.connect(settings)
    yield
    if db.client is not None:
        await db.client.drop_database(db.name)
    await db.disconnect()


@pytest_asyncio.fixture
async def client(mongo_connection) -> AsyncClient:
    """Возвращает асинхронный клиент, вызывающий приложение без сети."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
