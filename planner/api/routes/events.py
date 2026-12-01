"""Маршруты событий: CRUD поверх сервисного слоя."""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Query, Response, status

from api.dependencies import EventServiceDep
from schemas.common import ErrorResponse, Message
from schemas.events import EventCreate, EventCreated, EventRead, EventUpdate

router = APIRouter(prefix="/event", tags=["events"])


@router.get(
    "/",
    response_model=list[EventRead],
    summary="Получить список событий",
    responses={200: {"description": "Страница событий"}},
)
async def retrieve_all_events(
    service: EventServiceDep,
    response: Response,
    skip: Annotated[int, Query(ge=0, description="Сколько документов пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 20,
    tag: Annotated[str | None, Query(max_length=50, description="Фильтр по тегу")] = None,
    search: Annotated[
        str | None,
        Query(max_length=120, description="Поиск по названию"),
    ] = None,
) -> list[EventRead]:
    """Возвращает страницу событий с общим числом в заголовке X-Total-Count."""
    events, total = await service.list_events(
        skip=skip,
        limit=limit,
        tag=tag,
        search=search,
    )
    response.headers["X-Total-Count"] = str(total)
    return [EventRead.from_document(event) for event in events]


@router.get(
    "/{id}",
    response_model=EventRead,
    summary="Получить событие по идентификатору",
    responses={404: {"model": ErrorResponse, "description": "Событие не найдено"}},
)
async def retrieve_event(id: PydanticObjectId, service: EventServiceDep) -> EventRead:
    """Возвращает одно событие или 404."""
    event = await service.get_event(id)
    return EventRead.from_document(event)


@router.post(
    "/new",
    response_model=EventCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Создать событие",
    responses={422: {"description": "Ошибка валидации тела запроса"}},
)
async def create_event(payload: EventCreate, service: EventServiceDep) -> EventCreated:
    """Создаёт событие и возвращает его идентификатор."""
    event = await service.create_event(payload)
    return EventCreated(event=EventRead.from_document(event))


@router.put(
    "/{id}",
    response_model=EventRead,
    summary="Обновить событие",
    responses={404: {"model": ErrorResponse, "description": "Событие не найдено"}},
)
async def update_event(
    id: PydanticObjectId,
    payload: EventUpdate,
    service: EventServiceDep,
) -> EventRead:
    """Частично обновляет событие: меняются только переданные поля."""
    event = await service.update_event(id, payload)
    return EventRead.from_document(event)


@router.delete(
    "/{id}",
    response_model=Message,
    summary="Удалить событие",
    responses={404: {"model": ErrorResponse, "description": "Событие не найдено"}},
)
async def delete_event(id: PydanticObjectId, service: EventServiceDep) -> Message:
    """Удаляет событие по идентификатору."""
    await service.delete_event(id)
    return Message(message="Event deleted successfully")
