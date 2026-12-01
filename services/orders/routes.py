"""Маршруты сервиса К3: оформление, оплата, принятие и выполнение заказов."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.orders.database import get_session
from services.orders.models import (
    DraftCreate,
    DraftRead,
    HistoryRead,
    Order,
    OrderAccept,
    OrderCancel,
    OrderComplete,
    OrderCreate,
    OrderDetail,
    OrderDraft,
    OrderPaid,
    OrderRead,
    OrderStatusHistory,
)
from shared.clients import ServiceCallError, audit, call, notify
from shared.clock import utcnow

router = APIRouter(tags=["orders"])

FEE = 50


async def _owner(owner_id: int) -> dict:
    user = await call("identity", "GET", f"/users/{owner_id}")
    if user["role"] != "owner":
        raise HTTPException(status_code=409, detail="Заказ оформляет владелец питомца")
    return user


async def _executor(executor_id: int) -> dict:
    user = await call("identity", "GET", f"/users/{executor_id}")
    if user["role"] != "executor":
        raise HTTPException(status_code=409, detail="Действие выполняет исполнитель")
    return user


async def _pet_belongs_to_owner(owner_id: int, pet_id: int) -> dict:
    pets = await call("identity", "GET", f"/users/{owner_id}/pets")
    pet = next((item for item in pets if item["id"] == pet_id), None)
    if not pet:
        raise HTTPException(status_code=404, detail="Питомец не найден у владельца")
    return pet


async def _offer(offer_id: int) -> dict:
    try:
        offer = await call("catalog", "GET", f"/executor-services/{offer_id}")
    except ServiceCallError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=404, detail="Предложение исполнителя не найдено")
        raise
    if offer["status"] != "active" or not offer["is_public"]:
        raise HTTPException(status_code=409, detail="Предложение недоступно для заказа")
    return offer


def _order_or_404(session: Session, order_id: int) -> Order:
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order


def _history(session: Session, order_id: int) -> list[HistoryRead]:
    rows = session.exec(
        select(OrderStatusHistory)
        .where(OrderStatusHistory.order_id == order_id)
        .order_by(OrderStatusHistory.id)
    ).all()
    return [HistoryRead.model_validate(item, from_attributes=True) for item in rows]


def _detail(session: Session, order: Order) -> OrderDetail:
    data = OrderRead.model_validate(order, from_attributes=True).model_dump()
    return OrderDetail(**data, history=_history(session, order.id))


def _change_status(
    session: Session,
    order: Order,
    to_status: str,
    changed_by: int,
) -> None:
    session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=order.status,
            to_status=to_status,
            changed_by=changed_by,
        )
    )
    order.status = to_status
    order.updated_at = utcnow()
    session.add(order)


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    orders = session.exec(select(func.count()).select_from(Order)).one()
    return {"service": "orders", "status": "ok", "orders": orders}


@router.post(
    "/orders",
    response_model=OrderDetail,
    status_code=status.HTTP_201_CREATED,
    summary="UC-1. Оформить заказ",
    description="Рассчитывает стоимость как цену предложения плюс сбор 50 рублей.",
)
async def create_order(
    body: OrderCreate,
    session: Session = Depends(get_session),
) -> OrderDetail:
    owner = await _owner(body.owner_id)
    await _pet_belongs_to_owner(body.owner_id, body.pet_id)
    offer = await _offer(body.executor_service_id)

    max_number = session.exec(select(func.max(Order.number))).one()
    number = (max_number or 127) + 1
    price = int(offer["price"])
    order = Order(
        number=number,
        owner_id=body.owner_id,
        executor_id=offer["executor_id"],
        service_id=offer["service_id"],
        executor_service_id=offer["id"],
        pet_id=body.pet_id,
        scheduled_date=body.scheduled_date,
        scheduled_time=body.scheduled_time,
        address=body.address,
        comment=body.comment,
        price=price,
        fee=FEE,
        total=price + FEE,
        status="created",
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status="created",
            changed_by=owner["id"],
        )
    )
    session.commit()
    session.refresh(order)

    await notify(
        owner["id"],
        "Заказ создан",
        f"Заказ №{order.number} на сумму {order.total} рублей ожидает оплаты.",
    )
    await notify(
        order.executor_id,
        "Новый заказ",
        f"Поступил заказ №{order.number} на услугу «{offer['service_name']}».",
    )
    await audit(owner["id"], "order", order.id, f"Создан заказ №{order.number}")
    return _detail(session, order)


@router.get(
    "/orders",
    response_model=list[OrderRead],
    summary="UC-3. Список заказов",
    description="Фильтры по владельцу, исполнителю и статусу.",
)
def list_orders(
    owner_id: int | None = None,
    executor_id: int | None = None,
    order_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[OrderRead]:
    statement = select(Order)
    if owner_id:
        statement = statement.where(Order.owner_id == owner_id)
    if executor_id:
        statement = statement.where(Order.executor_id == executor_id)
    if order_status:
        statement = statement.where(Order.status == order_status)
    orders = session.exec(statement.order_by(Order.id.desc())).all()
    return [OrderRead.model_validate(item, from_attributes=True) for item in orders]


@router.get(
    "/orders/{order_id}",
    response_model=OrderDetail,
    summary="UC-3. Карточка заказа",
)
def get_order(order_id: int, session: Session = Depends(get_session)) -> OrderDetail:
    return _detail(session, _order_or_404(session, order_id))


@router.get(
    "/orders/{order_id}/history",
    response_model=list[HistoryRead],
    summary="UC-3. История статусов заказа",
)
def get_history(order_id: int, session: Session = Depends(get_session)) -> list[HistoryRead]:
    _order_or_404(session, order_id)
    return _history(session, order_id)


@router.post(
    "/orders/{order_id}/mark-paid",
    response_model=OrderDetail,
    summary="UC-2. Отметить заказ оплаченным",
    description="Внутренний вызов сервиса платежей после успешной авторизации.",
)
async def mark_paid(
    order_id: int,
    body: OrderPaid,
    session: Session = Depends(get_session),
) -> OrderDetail:
    order = _order_or_404(session, order_id)
    if order.status == "paid":
        return _detail(session, order)
    if order.status != "created":
        raise HTTPException(status_code=409, detail="Заказ нельзя перевести в статус «оплачен»")
    _change_status(session, order, "paid", body.payer_id)
    session.commit()
    session.refresh(order)
    await notify(
        order.owner_id,
        "Оплата получена",
        f"Заказ №{order.number} оплачен, сумма {order.total} рублей.",
    )
    await audit(body.payer_id, "order", order.id, f"Оплачен заказ №{order.number}")
    return _detail(session, order)


@router.post(
    "/orders/{order_id}/accept",
    response_model=OrderDetail,
    summary="UC-7. Принять заказ",
)
async def accept_order(
    order_id: int,
    body: OrderAccept,
    session: Session = Depends(get_session),
) -> OrderDetail:
    await _executor(body.executor_id)
    order = _order_or_404(session, order_id)
    if order.status != "paid":
        raise HTTPException(status_code=409, detail="Принять можно только оплаченный заказ")
    if order.executor_id and order.executor_id != body.executor_id:
        raise HTTPException(status_code=403, detail="Заказ адресован другому исполнителю")
    if not order.executor_id:
        order.executor_id = body.executor_id
    _change_status(session, order, "in_work", body.executor_id)
    session.commit()
    session.refresh(order)
    await notify(
        order.owner_id,
        "Заказ принят",
        f"Исполнитель принял заказ №{order.number}.",
    )
    await audit(body.executor_id, "order", order.id, f"Заказ №{order.number} принят")
    return _detail(session, order)


@router.post(
    "/orders/{order_id}/complete",
    response_model=OrderDetail,
    summary="UC-8. Отметить выполнение",
    description="Завершает заказ и начисляет стоимость услуги на баланс исполнителя.",
)
async def complete_order(
    order_id: int,
    body: OrderComplete,
    session: Session = Depends(get_session),
) -> OrderDetail:
    await _executor(body.executor_id)
    order = _order_or_404(session, order_id)
    if order.status != "in_work":
        raise HTTPException(status_code=409, detail="Завершить можно только заказ в работе")
    if order.executor_id != body.executor_id:
        raise HTTPException(status_code=403, detail="Заказ выполняет другой исполнитель")

    _change_status(session, order, "completed", body.executor_id)
    session.commit()
    session.refresh(order)

    await call(
        "payments",
        "POST",
        "/balance/credit",
        json={
            "executor_id": order.executor_id,
            "order_id": order.id,
            "amount": order.price,
        },
    )
    await notify(
        order.owner_id,
        "Заказ выполнен",
        f"Заказ №{order.number} завершён. Оставьте отзыв об исполнителе.",
    )
    await notify(
        order.executor_id,
        "Начисление",
        f"На баланс зачислено {order.price} рублей за заказ №{order.number}.",
    )
    await audit(body.executor_id, "order", order.id, f"Заказ №{order.number} завершён")
    return _detail(session, order)


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderDetail,
    summary="Отменить заказ",
)
async def cancel_order(
    order_id: int,
    body: OrderCancel,
    session: Session = Depends(get_session),
) -> OrderDetail:
    order = _order_or_404(session, order_id)
    if order.status not in ("created", "paid"):
        raise HTTPException(status_code=409, detail="Заказ уже выполняется или завершён")
    if body.actor_id not in (order.owner_id, order.executor_id):
        raise HTTPException(status_code=403, detail="Отменить заказ может участник заказа")
    _change_status(session, order, "cancelled", body.actor_id)
    session.commit()
    session.refresh(order)
    await notify(
        order.owner_id,
        "Заказ отменён",
        f"Заказ №{order.number} отменён. Причина: {body.reason or 'не указана'}.",
    )
    return _detail(session, order)


@router.post(
    "/drafts",
    response_model=DraftRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-1. Сохранить черновик заказа",
)
async def create_draft(
    body: DraftCreate,
    session: Session = Depends(get_session),
) -> DraftRead:
    await _owner(body.owner_id)
    await _pet_belongs_to_owner(body.owner_id, body.pet_id)
    offer = await _offer(body.executor_service_id)
    draft = OrderDraft(
        owner_id=body.owner_id,
        service_id=offer["service_id"],
        executor_service_id=offer["id"],
        pet_id=body.pet_id,
        scheduled_date=body.scheduled_date,
        scheduled_time=body.scheduled_time,
        address=body.address,
        comment=body.comment,
    )
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return DraftRead.model_validate(draft, from_attributes=True)


@router.get(
    "/drafts",
    response_model=list[DraftRead],
    summary="Черновики владельца",
)
def list_drafts(
    owner_id: int,
    session: Session = Depends(get_session),
) -> list[DraftRead]:
    drafts = session.exec(
        select(OrderDraft).where(OrderDraft.owner_id == owner_id).order_by(OrderDraft.id.desc())
    ).all()
    return [DraftRead.model_validate(item, from_attributes=True) for item in drafts]


@router.delete("/drafts/{draft_id}", summary="Удалить черновик")
def delete_draft(draft_id: int, session: Session = Depends(get_session)) -> dict:
    draft = session.get(OrderDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Черновик не найден")
    session.delete(draft)
    session.commit()
    return {"message": "Черновик удалён"}
