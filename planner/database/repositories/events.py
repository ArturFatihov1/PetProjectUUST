"""Репозиторий событий: доступ к коллекции events."""

from database.repositories.base import BaseRepository
from models.events import Event


class EventRepository(BaseRepository[Event]):
    """Операции чтения и записи для документов Event."""

    def __init__(self) -> None:
        super().__init__(Event)

    async def list(
        self,
        skip: int = 0,
        limit: int = 100,
        tag: str | None = None,
    ) -> list[Event]:
        """Возвращает страницу событий с необязательным фильтром по тегу."""
        query = Event.find({"tags": tag}) if tag else Event.find()
        return await query.sort(-Event.created_at).skip(skip).limit(limit).to_list()

    async def count(self, tag: str | None = None) -> int:
        """Считает события с учётом фильтра по тегу."""
        query = Event.find({"tags": tag}) if tag else Event.find()
        return await query.count()
