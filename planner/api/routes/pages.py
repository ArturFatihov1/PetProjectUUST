"""HTML-страницы Planner: список, карточка, формы и удаление."""

from math import ceil
from typing import Annotated

from bson import ObjectId
from beanie import PydanticObjectId
from fastapi import APIRouter, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from api.dependencies import EventServiceDep
from api.forms import validate_event_form
from api.templates import templates
from core.exceptions import NotFoundError
from models.events import Event
from schemas.events import EventUpdate
from services.events import EventService

router = APIRouter(prefix="/ui", tags=["ui"], include_in_schema=False)
PER_PAGE = 6

EMPTY_VALUES = {
    "title": "",
    "image": "",
    "description": "",
    "tags": "",
    "location": "",
}


async def _get_event(event_id: str, service: EventService) -> Event:
    """Находит событие по строковому идентификатору или возвращает 404."""
    if not ObjectId.is_valid(event_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Событие с указанным идентификатором не найдено.",
        )
    try:
        return await service.get_event(PydanticObjectId(event_id))
    except NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error.detail,
        ) from error


def _render_form(
    request: Request,
    *,
    mode: str,
    values: dict[str, str],
    errors: dict[str, str],
    event: Event | None = None,
    status_code: int = status.HTTP_200_OK,
):
    """Показывает форму создания или редактирования события."""
    if mode == "create":
        heading = "Новое событие"
        eyebrow = "Создание"
        lead = "Заполните поля, чтобы добавить событие в планировщик."
        submit_label = "Создать событие"
        form_action = request.url_for("web_event_create")
        cancel_url = request.url_for("web_index")
        active_page = "create"
    else:
        heading = "Редактирование события"
        eyebrow = "Изменение"
        lead = "Обновите данные события и сохраните изменения."
        submit_label = "Сохранить изменения"
        form_action = request.url_for("web_event_update", event_id=event.id)
        cancel_url = request.url_for("web_event_detail", event_id=event.id)
        active_page = "events"

    return templates.TemplateResponse(
        request,
        "form.html",
        {
            "mode": mode,
            "heading": heading,
            "eyebrow": eyebrow,
            "lead": lead,
            "submit_label": submit_label,
            "form_action": str(form_action),
            "cancel_url": str(cancel_url),
            "values": values,
            "errors": errors,
            "active_page": active_page,
        },
        status_code=status_code,
    )


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
@router.get("", response_class=HTMLResponse, name="web_index")
async def index(
    request: Request,
    service: EventServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    tag: Annotated[str, Query(max_length=50)] = "",
    search: Annotated[str, Query(max_length=120)] = "",
):
    """Показывает список событий с поиском, фильтром и пагинацией."""
    tag = tag.strip()
    search = search.strip()

    events, total = await service.list_events(
        skip=(page - 1) * PER_PAGE,
        limit=PER_PAGE,
        tag=tag or None,
        search=search or None,
    )
    pages = max(1, ceil(total / PER_PAGE))
    if page > pages:
        page = pages
        events, total = await service.list_events(
            skip=(page - 1) * PER_PAGE,
            limit=PER_PAGE,
            tag=tag or None,
            search=search or None,
        )

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "events": events,
            "total": total,
            "page": page,
            "pages": pages,
            "tag": tag,
            "search": search,
            "active_page": "events",
        },
    )


@router.get("/events/new", response_class=HTMLResponse, name="web_event_new")
async def new_event_form(request: Request):
    """Показывает пустую форму создания события."""
    return _render_form(
        request,
        mode="create",
        values=dict(EMPTY_VALUES),
        errors={},
    )


@router.post("/events/new", response_class=HTMLResponse, name="web_event_create")
async def create_event_form(
    request: Request,
    service: EventServiceDep,
    title: str = Form(""),
    image: str = Form(""),
    description: str = Form(""),
    tags: str = Form(""),
    location: str = Form(""),
):
    """Проверяет форму, создаёт событие и переводит на его страницу."""
    values, errors, payload = validate_event_form(
        title=title,
        image=image,
        description=description,
        tags=tags,
        location=location,
    )
    if errors:
        return _render_form(
            request,
            mode="create",
            values=values,
            errors=errors,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    event = await service.create_event(payload)
    url = request.url_for("web_event_detail", event_id=event.id)
    return RedirectResponse(
        f"{url}?created=1",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get(
    "/events/{event_id}",
    response_class=HTMLResponse,
    name="web_event_detail",
)
async def event_detail(
    request: Request,
    event_id: str,
    service: EventServiceDep,
):
    """Показывает подробную страницу события."""
    event = await _get_event(event_id, service)
    return templates.TemplateResponse(
        request,
        "detail.html",
        {"event": event, "active_page": "events"},
    )


@router.get(
    "/events/{event_id}/edit",
    response_class=HTMLResponse,
    name="web_event_edit",
)
async def edit_event_form(
    request: Request,
    event_id: str,
    service: EventServiceDep,
):
    """Показывает форму с текущими значениями события."""
    event = await _get_event(event_id, service)
    values = {
        "title": event.title,
        "image": event.image,
        "description": event.description,
        "tags": ", ".join(event.tags),
        "location": event.location,
    }
    return _render_form(
        request,
        mode="edit",
        values=values,
        errors={},
        event=event,
    )


@router.post(
    "/events/{event_id}/edit",
    response_class=HTMLResponse,
    name="web_event_update",
)
async def update_event_form(
    request: Request,
    event_id: str,
    service: EventServiceDep,
    title: str = Form(""),
    image: str = Form(""),
    description: str = Form(""),
    tags: str = Form(""),
    location: str = Form(""),
):
    """Проверяет форму и сохраняет изменения события."""
    event = await _get_event(event_id, service)
    values, errors, payload = validate_event_form(
        title=title,
        image=image,
        description=description,
        tags=tags,
        location=location,
    )
    if errors:
        return _render_form(
            request,
            mode="edit",
            values=values,
            errors=errors,
            event=event,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    await service.update_event(event.id, EventUpdate(**payload.model_dump()))
    url = request.url_for("web_event_detail", event_id=event.id)
    return RedirectResponse(
        f"{url}?updated=1",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/events/{event_id}/delete", name="web_event_delete")
async def delete_event_form(
    request: Request,
    event_id: str,
    service: EventServiceDep,
):
    """Удаляет событие и возвращает список с сообщением."""
    event = await _get_event(event_id, service)
    await service.delete_event(event.id)
    url = request.url_for("web_index")
    return RedirectResponse(
        f"{url}?deleted=1",
        status_code=status.HTTP_303_SEE_OTHER,
    )
