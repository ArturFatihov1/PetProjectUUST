"""Маршруты сквозного сервиса уведомлений."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.notifications.database import get_session
from services.notifications.models import Notification, NotificationCreate, NotificationRead

router = APIRouter(tags=["notifications"])


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    total = session.exec(select(func.count()).select_from(Notification)).one()
    return {"service": "notifications", "status": "ok", "notifications": total}


@router.post(
    "/notifications",
    response_model=NotificationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать уведомление",
    description="Сквозной сервис принимает событие и фиксирует отправку письма.",
)
def create_notification(
    body: NotificationCreate,
    session: Session = Depends(get_session),
) -> NotificationRead:
    item = Notification(**body.model_dump())
    session.add(item)
    session.commit()
    session.refresh(item)
    return NotificationRead.model_validate(item, from_attributes=True)


@router.get(
    "/notifications",
    response_model=list[NotificationRead],
    summary="Уведомления пользователя",
)
def list_notifications(
    user_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> list[NotificationRead]:
    statement = select(Notification)
    if user_id:
        statement = statement.where(Notification.user_id == user_id)
    items = session.exec(statement.order_by(Notification.id.desc()).limit(limit)).all()
    return [NotificationRead.model_validate(item, from_attributes=True) for item in items]
