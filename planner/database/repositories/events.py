"""Репозиторий событий: доступ к коллекции events."""

import re

from database.repositories.base import BaseRepository
from models.events import Event


class EventRepository(BaseRepository[Event]):
    """Операции чтения и записи для документов Event."""

    def __init__(self) -> None:
        super().__init__(Event)

    @staticmethod
    def _query(tag: str | None = None, search: str | None = None):
        """Собирает фильтр по тегу и подстроке названия."""
        filters: dict = {}
        if tag:
            filters["tags"] = tag
        if search:
            filters["title"] = {"$regex": re.escape(search), "$options": "i"}
        return Event.find(filters) if filters else Event.find()

    async def list(
        self,
        skip: int = 0,
        limit: int = 100,
        tag: str | None = None,
        search: str | None = None,
    ) -> list[Event]:
        """Возвращает страницу событий с фильтрами по тегу и названию."""
        query = self._query(tag, search)
        return await query.sort(-Event.created_at).skip(skip).limit(limit).to_list()

    async def count(
        self,
        tag: str | None = None,
        search: str | None = None,
    ) -> int:
        """Считает события с учётом фильтров."""
        return await self._query(tag, search).count()
