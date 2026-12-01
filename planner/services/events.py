"""Бизнес-логика работы с событиями."""

from beanie import PydanticObjectId

from core.exceptions import NotFoundError
from database.repositories.events import EventRepository
from models.events import Event, utcnow
from schemas.events import EventCreate, EventUpdate


class EventService:
    """Правила работы с событиями, независимые от HTTP и MongoDB."""

    def __init__(self, repository: EventRepository) -> None:
        self.repository = repository

    async def list_events(
        self,
        skip: int = 0,
        limit: int = 100,
        tag: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Event], int]:
        """Возвращает страницу событий и общее число подходящих документов."""
        events = await self.repository.list(
            skip=skip,
            limit=limit,
            tag=tag,
            search=search,
        )
        total = await self.repository.count(tag=tag, search=search)
        return events, total

    async def get_event(self, event_id: PydanticObjectId) -> Event:
        """Возвращает событие или выбрасывает NotFoundError."""
        event = await self.repository.get(event_id)
        if event is None:
            raise NotFoundError("Event with supplied ID does not exist")
        return event

    async def create_event(self, payload: EventCreate) -> Event:
        """Создаёт событие из проверенных данных запроса."""
        event = Event(**payload.model_dump())
        return await self.repository.create(event)

    async def update_event(
        self,
        event_id: PydanticObjectId,
        payload: EventUpdate,
    ) -> Event:
        """Частично обновляет событие, сохраняя незаполненные поля."""
        event = await self.get_event(event_id)
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        if changes:
            changes["updated_at"] = utcnow()
        return await self.repository.update(event, changes)

    async def delete_event(self, event_id: PydanticObjectId) -> None:
        """Удаляет событие или выбрасывает NotFoundError."""
        event = await self.get_event(event_id)
        await self.repository.delete(event)
