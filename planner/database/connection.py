"""Подключение к MongoDB и управление жизненным циклом клиента."""

import logging
from typing import Optional

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from core.config import Settings, get_settings
from models.events import Event
from models.users import User

logger = logging.getLogger(__name__)


class Database:
    """Асинхронный клиент MongoDB, зарегистрированный в Beanie."""

    def __init__(self) -> None:
        self._client: Optional[AsyncIOMotorClient] = None
        self._database: Optional[AsyncIOMotorDatabase] = None

    @property
    def client(self) -> Optional[AsyncIOMotorClient]:
        return self._client

    @property
    def database(self) -> Optional[AsyncIOMotorDatabase]:
        return self._database

    @property
    def name(self) -> str:
        return self._database.name if self._database is not None else ""

    async def connect(self, settings: Settings | None = None) -> None:
        """Создаёт клиент, выбирает базу и регистрирует документы Beanie."""
        settings = settings or get_settings()
        self._client = AsyncIOMotorClient(settings.database_url)
        self._database = self._client.get_default_database(
            default=settings.database_name
        )
        await self._client.admin.command("ping")
        await init_beanie(
            database=self._database,
            document_models=[Event, User],
        )
        logger.info(
            "MongoDB подключена: %s, коллекции events и users",
            self._database.name,
        )

    async def disconnect(self) -> None:
        """Закрывает соединение с MongoDB."""
        if self._client is not None:
            self._client.close()
            self._client = None
            self._database = None
            logger.info("Соединение с MongoDB закрыто")

    async def ping(self) -> bool:
        """Проверяет доступность сервера MongoDB."""
        if self._client is None:
            return False
        await self._client.admin.command("ping")
        return True


db = Database()


async def init_database(settings: Settings | None = None) -> None:
    """Инициализирует подключение при старте приложения."""
    await db.connect(settings)


async def close_database() -> None:
    """Закрывает подключение при остановке приложения."""
    await db.disconnect()
