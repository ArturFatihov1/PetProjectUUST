"""Маршруты сервиса К6: обращения, вложения, переписка и решения."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.support.database import get_session
from services.support.models import (
    AttachmentRead,
    Decision,
    DecisionCreate,
    DecisionRead,
    MessageCreate,
    MessageRead,
    Ticket,
    TicketAttachment,
    TicketCreate,
    TicketDetail,
    TicketMessage,
    TicketRead,
)
from shared.clients import ServiceCallError, audit, call, notify
from shared.clock import utcnow
from shared.config import UPLOAD_DIR

router = APIRouter(tags=["support"])

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".png": "PNG", ".jpg": "JPG", ".jpeg": "JPG", ".pdf": "PDF"}
TICKET_LIFETIME = timedelta(hours=24)


async def _user(user_id: int) -> dict:
    return await call("identity", "GET", f"/users/{user_id}")


async def _support(user_id: int) -> dict:
    user = await _user(user_id)
    if user["role"] not in ("support", "admin"):
        raise HTTPException(status_code=403, detail="Требуются права техподдержки")
    return user


async def _order(order_id: int) -> dict:
    try:
        return await call("orders", "GET", f"/orders/{order_id}")
    except ServiceCallError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        raise


def _ticket_or_404(session: Session, ticket_id: int) -> Ticket:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Обращение не найдено")
    return ticket


def _mark_overdue(ticket: Ticket) -> None:
    if ticket.status in ("new", "in_work") and ticket.due_at < utcnow():
        ticket.status = "overdue"


def _detail(session: Session, ticket: Ticket) -> TicketDetail:
    attachments = session.exec(
        select(TicketAttachment).where(TicketAttachment.ticket_id == ticket.id)
    ).all()
    messages = session.exec(
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket.id)
        .order_by(TicketMessage.id)
    ).all()
    decisions = session.exec(
        select(Decision).where(Decision.ticket_id == ticket.id).order_by(Decision.id)
    ).all()
    base = TicketRead.model_validate(ticket, from_attributes=True).model_dump()
    return TicketDetail(
        **base,
        attachments=[
            AttachmentRead.model_validate(item, from_attributes=True) for item in attachments
        ],
        messages=[MessageRead.model_validate(item, from_attributes=True) for item in messages],
        decisions=[
            DecisionRead.model_validate(item, from_attributes=True) for item in decisions
        ],
    )


def _next_code(session: Session) -> str:
    codes = session.exec(select(Ticket.code)).all()
    numbers = []
    for code in codes:
        try:
            numbers.append(int(code.split("-", 1)[1]))
        except (IndexError, ValueError):
            continue
    return f"T-{(max(numbers) if numbers else 338) + 1}"


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    tickets = session.exec(select(func.count()).select_from(Ticket)).one()
    return {"service": "support", "status": "ok", "tickets": tickets}


@router.post(
    "/tickets",
    response_model=TicketRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-6. Обратиться в поддержку",
    description="Регистрирует обращение с номером вида T-339 и сроком реакции 24 часа.",
)
async def create_ticket(
    body: TicketCreate,
    session: Session = Depends(get_session),
) -> TicketRead:
    author = await _user(body.author_id)
    if author["role"] != "owner":
        raise HTTPException(status_code=409, detail="Обращение создаёт владелец питомца")
    if body.category in ("refund", "dispute"):
        if body.order_id is None:
            raise HTTPException(status_code=422, detail="Для возврата или спора нужен заказ")
        await _order(body.order_id)
    elif body.order_id is not None:
        await _order(body.order_id)

    ticket = Ticket(
        code=_next_code(session),
        category=body.category,
        author_id=body.author_id,
        order_id=body.order_id,
        subject=body.subject,
        body=body.body,
        status="new",
        due_at=utcnow() + TICKET_LIFETIME,
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)

    await notify(
        author["id"],
        "Обращение зарегистрировано",
        f"Обращение {ticket.code} принято. Ответ поступит в течение 24 часов.",
    )
    await audit(author["id"], "ticket", ticket.id, f"Создано обращение {ticket.code}")
    return TicketRead.model_validate(ticket, from_attributes=True)


@router.get(
    "/tickets",
    response_model=list[TicketRead],
    summary="Очередь обращений",
    description="Фильтры по категории, статусу и автору. Просроченные обращения помечаются.",
)
def list_tickets(
    category: str | None = None,
    ticket_status: str | None = Query(default=None, alias="status"),
    author_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[TicketRead]:
    tickets = session.exec(select(Ticket).order_by(Ticket.id.desc())).all()
    changed = False
    for ticket in tickets:
        before = ticket.status
        _mark_overdue(ticket)
        if ticket.status != before:
            session.add(ticket)
            changed = True
    if changed:
        session.commit()

    result = []
    for ticket in tickets:
        if category and ticket.category != category:
            continue
        if ticket_status and ticket.status != ticket_status:
            continue
        if author_id and ticket.author_id != author_id:
            continue
        result.append(TicketRead.model_validate(ticket, from_attributes=True))
    return result


@router.get(
    "/tickets/{ticket_id}",
    response_model=TicketDetail,
    summary="Карточка обращения",
)
def get_ticket(ticket_id: int, session: Session = Depends(get_session)) -> TicketDetail:
    ticket = _ticket_or_404(session, ticket_id)
    before = ticket.status
    _mark_overdue(ticket)
    if ticket.status != before:
        session.add(ticket)
        session.commit()
        session.refresh(ticket)
    return _detail(session, ticket)


@router.post(
    "/tickets/{ticket_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-6. Прикрепить файл",
    description="Принимает PNG, JPG или PDF размером до 10 МБ.",
)
async def upload_attachment(
    ticket_id: int,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> AttachmentRead:
    ticket = _ticket_or_404(session, ticket_id)
    file_name = Path(file.filename or "file").name
    extension = Path(file_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Допустимы форматы PNG, JPG и PDF")

    content = await file.read()
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(status_code=413, detail="Размер файла превышает 10 МБ")

    target_dir = UPLOAD_DIR / f"ticket_{ticket.id}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / file_name
    target.write_bytes(content)

    attachment = TicketAttachment(
        ticket_id=ticket.id,
        file_name=file_name,
        file_type=ALLOWED_EXTENSIONS[extension],
        file_ref=str(target.relative_to(UPLOAD_DIR)).replace("\\", "/"),
        size_bytes=len(content),
    )
    session.add(attachment)
    session.commit()
    session.refresh(attachment)
    return AttachmentRead.model_validate(attachment, from_attributes=True)


@router.post(
    "/tickets/{ticket_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-13. Ответить в обращении",
)
async def add_message(
    ticket_id: int,
    body: MessageCreate,
    session: Session = Depends(get_session),
) -> MessageRead:
    ticket = _ticket_or_404(session, ticket_id)
    await _user(body.author_id)
    if ticket.status == "resolved":
        raise HTTPException(status_code=409, detail="Обращение уже закрыто")

    message = TicketMessage(ticket_id=ticket.id, author_id=body.author_id, body=body.body)
    session.add(message)
    if ticket.status == "new":
        ticket.status = "in_work"
        session.add(ticket)
    session.commit()
    session.refresh(message)
    await audit(body.author_id, "ticket", ticket.id, f"Сообщение по обращению {ticket.code}")
    return MessageRead.model_validate(message, from_attributes=True)


@router.post(
    "/tickets/{ticket_id}/decisions",
    response_model=TicketDetail,
    status_code=status.HTTP_201_CREATED,
    summary="UC-12, UC-13. Принять решение по обращению",
    description="Полный или частичный возврат, отказ либо эскалация спора.",
)
async def decide_ticket(
    ticket_id: int,
    body: DecisionCreate,
    session: Session = Depends(get_session),
) -> TicketDetail:
    support = await _support(body.support_id)
    ticket = _ticket_or_404(session, ticket_id)
    if ticket.status == "resolved":
        raise HTTPException(status_code=409, detail="Обращение уже закрыто")
    if body.type in ("full_refund", "partial_refund"):
        if ticket.order_id is None:
            raise HTTPException(status_code=422, detail="У обращения нет связанного заказа")
        refund_type = "full" if body.type == "full_refund" else "partial"
        refund = await call(
            "payments",
            "POST",
            "/refunds",
            json={
                "order_id": ticket.order_id,
                "ticket_id": ticket.id,
                "type": refund_type,
                "amount": body.amount,
                "reason": body.comment or f"Решение по обращению {ticket.code}",
            },
        )
        amount = int(refund["amount"])
    else:
        amount = 0

    decision = Decision(
        ticket_id=ticket.id,
        type=body.type,
        amount=amount,
        comment=body.comment,
        support_id=support["id"],
    )
    session.add(decision)
    ticket.status = "in_work" if body.type == "escalation" else "resolved"
    session.add(ticket)
    session.commit()
    session.refresh(ticket)

    await notify(
        ticket.author_id,
        "Решение по обращению",
        f"Обращение {ticket.code}: {body.type}. {body.comment}",
    )
    await audit(
        support["id"],
        "ticket",
        ticket.id,
        f"Решение {body.type} по обращению {ticket.code}",
    )
    return _detail(session, ticket)
