"""Маршруты сквозного сервиса журнала действий."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.audit.database import get_session
from services.audit.models import AuditCreate, AuditLog, AuditRead

router = APIRouter(tags=["audit"])


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    total = session.exec(select(func.count()).select_from(AuditLog)).one()
    return {"service": "audit", "status": "ok", "events": total}


@router.post(
    "/audit",
    response_model=AuditRead,
    status_code=status.HTTP_201_CREATED,
    summary="Записать событие в журнал",
    description="Сквозной сервис фиксирует действия пользователей и сервисов.",
)
def create_event(
    body: AuditCreate,
    session: Session = Depends(get_session),
) -> AuditRead:
    item = AuditLog(**body.model_dump())
    session.add(item)
    session.commit()
    session.refresh(item)
    return AuditRead.model_validate(item, from_attributes=True)


@router.get(
    "/audit",
    response_model=list[AuditRead],
    summary="Журнал действий",
)
def list_events(
    object_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> list[AuditRead]:
    statement = select(AuditLog)
    if object_type:
        statement = statement.where(AuditLog.object_type == object_type)
    items = session.exec(statement.order_by(AuditLog.id.desc()).limit(limit)).all()
    return [AuditRead.model_validate(item, from_attributes=True) for item in items]
