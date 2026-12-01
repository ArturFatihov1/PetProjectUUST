"""Маршруты сервиса К4: платежи, возвраты, баланс и вывод средств."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.payments.database import get_session
from services.payments.models import (
    BalanceCredit,
    BalanceRead,
    BalanceTransaction,
    BalanceTransactionRead,
    Payment,
    PaymentCreate,
    PaymentRead,
    Refund,
    RefundCreate,
    RefundRead,
    Withdrawal,
    WithdrawalCreate,
    WithdrawalRead,
)
from shared.clients import ServiceCallError, audit, call, notify
from shared.clock import utcnow

router = APIRouter(tags=["payments"])

MIN_WITHDRAWAL = 500


async def _order(order_id: int) -> dict:
    try:
        return await call("orders", "GET", f"/orders/{order_id}")
    except ServiceCallError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        raise


def _balance_data(session: Session, executor_id: int) -> BalanceRead:
    rows = session.exec(
        select(BalanceTransaction)
        .where(BalanceTransaction.executor_id == executor_id)
        .order_by(BalanceTransaction.id)
    ).all()
    available = sum(item.amount for item in rows)
    accrued = sum(item.amount for item in rows if item.type == "accrual")
    withdrawn = abs(sum(item.amount for item in rows if item.type == "payout"))
    return BalanceRead(
        executor_id=executor_id,
        available=available,
        accrued=accrued,
        withdrawn=withdrawn,
        transactions=[
            BalanceTransactionRead.model_validate(item, from_attributes=True)
            for item in rows
        ],
    )


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    payments = session.exec(select(func.count()).select_from(Payment)).one()
    return {"service": "payments", "status": "ok", "payments": payments}


@router.post(
    "/payments",
    response_model=PaymentRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-2. Оплатить заказ",
    description="Проводит карту через демонстрационный платёжный шлюз и помечает заказ оплаченным.",
)
async def create_payment(
    body: PaymentCreate,
    session: Session = Depends(get_session),
) -> PaymentRead:
    order = await _order(body.order_id)
    if order["owner_id"] != body.payer_id:
        raise HTTPException(status_code=403, detail="Платёж вносит владелец заказа")
    if order["status"] != "created":
        raise HTTPException(status_code=409, detail="Заказ не ожидает оплаты")

    digits = "".join(ch for ch in body.card_number if ch.isdigit())
    if len(digits) < 16:
        raise HTTPException(status_code=422, detail="Номер карты содержит менее 16 цифр")
    if not body.cvv.isdigit():
        raise HTTPException(status_code=422, detail="Код CVV должен содержать три цифры")

    payment = Payment(
        order_id=body.order_id,
        payer_id=body.payer_id,
        card_mask=f"**** **** **** {digits[-4:]}",
        amount=order["total"],
        status="created",
    )
    session.add(payment)
    session.commit()
    session.refresh(payment)

    failure_reason = None
    if body.simulate_failure:
        failure_reason = "Платёжный шлюз отклонил операцию (демонстрационный отказ)"
    elif digits.endswith("0000"):
        failure_reason = "Платёжный шлюз отклонил карту"

    if failure_reason:
        payment.status = "failed"
        payment.failure_reason = failure_reason
        session.add(payment)
        session.commit()
        session.refresh(payment)
        await notify(
            payment.payer_id,
            "Оплата не выполнена",
            f"Заказ №{order['number']}: {failure_reason}.",
        )
        return PaymentRead.model_validate(payment, from_attributes=True)

    payment.status = "succeeded"
    payment.gateway_txn_id = f"GW-{uuid.uuid4().hex[:10].upper()}"
    session.add(payment)
    session.commit()
    session.refresh(payment)

    await call(
        "orders",
        "POST",
        f"/orders/{body.order_id}/mark-paid",
        json={"payer_id": body.payer_id, "payment_id": payment.id},
    )
    await notify(
        payment.payer_id,
        "Оплата получена",
        f"Заказ №{order['number']} оплачен на сумму {payment.amount} рублей.",
    )
    await audit(payment.payer_id, "payment", payment.id, f"Оплачен заказ №{order['number']}")
    return PaymentRead.model_validate(payment, from_attributes=True)


@router.get(
    "/payments",
    response_model=list[PaymentRead],
    summary="Список платежей",
)
def list_payments(
    order_id: int | None = None,
    payer_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[PaymentRead]:
    statement = select(Payment)
    if order_id:
        statement = statement.where(Payment.order_id == order_id)
    if payer_id:
        statement = statement.where(Payment.payer_id == payer_id)
    items = session.exec(statement.order_by(Payment.id.desc())).all()
    return [PaymentRead.model_validate(item, from_attributes=True) for item in items]


@router.post(
    "/refunds",
    response_model=RefundRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-12. Исполнить возврат",
    description="Создаёт полный или частичный возврат по успешному платежу заказа.",
)
async def create_refund(
    body: RefundCreate,
    session: Session = Depends(get_session),
) -> RefundRead:
    payment = session.exec(
        select(Payment)
        .where(Payment.order_id == body.order_id, Payment.status == "succeeded")
        .order_by(Payment.id.desc())
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Успешный платёж по заказу не найден")

    if body.type == "full":
        amount = payment.amount
    else:
        if body.amount is None or body.amount <= 0:
            raise HTTPException(status_code=422, detail="Укажите сумму частичного возврата")
        if body.amount >= payment.amount:
            raise HTTPException(
                status_code=422,
                detail="Частичный возврат меньше суммы платежа",
            )
        amount = body.amount

    refund = Refund(
        payment_id=payment.id,
        order_id=body.order_id,
        ticket_id=body.ticket_id,
        type=body.type,
        amount=amount,
        reason=body.reason,
        status="executed",
    )
    session.add(refund)
    session.commit()
    session.refresh(refund)

    await notify(
        payment.payer_id,
        "Возврат средств",
        f"По заказу {body.order_id} возвращено {amount} рублей.",
    )
    await audit(
        None,
        "refund",
        refund.id,
        f"Возврат {amount} рублей по заказу {body.order_id}",
    )
    return RefundRead.model_validate(refund, from_attributes=True)


@router.get(
    "/refunds",
    response_model=list[RefundRead],
    summary="Список возвратов",
)
def list_refunds(
    order_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[RefundRead]:
    statement = select(Refund)
    if order_id:
        statement = statement.where(Refund.order_id == order_id)
    items = session.exec(statement.order_by(Refund.id.desc())).all()
    return [RefundRead.model_validate(item, from_attributes=True) for item in items]


@router.get(
    "/balance/{executor_id}",
    response_model=BalanceRead,
    summary="UC-11. Баланс исполнителя",
    description="Сумма операций баланса и список начислений и выплат.",
)
def get_balance(executor_id: int, session: Session = Depends(get_session)) -> BalanceRead:
    return _balance_data(session, executor_id)


@router.post(
    "/balance/credit",
    response_model=BalanceRead,
    summary="UC-8. Начислить оплату за заказ",
    description="Внутренний вызов сервиса заказов при завершении заказа.",
)
async def credit_balance(
    body: BalanceCredit,
    session: Session = Depends(get_session),
) -> BalanceRead:
    if body.order_id is not None:
        existing = session.exec(
            select(BalanceTransaction).where(
                BalanceTransaction.order_id == body.order_id,
                BalanceTransaction.type == "accrual",
            )
        ).first()
        if existing:
            return _balance_data(session, body.executor_id)

    session.add(
        BalanceTransaction(
            executor_id=body.executor_id,
            order_id=body.order_id,
            type="accrual",
            amount=body.amount,
        )
    )
    session.commit()
    await notify(
        body.executor_id,
        "Начисление",
        f"На баланс зачислено {body.amount} рублей.",
    )
    return _balance_data(session, body.executor_id)


@router.post(
    "/withdrawals",
    response_model=WithdrawalRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-11. Вывод средств",
    description="Минимальная сумма вывода 500 рублей, срок зачисления от 1 до 3 дней.",
)
async def create_withdrawal(
    body: WithdrawalCreate,
    session: Session = Depends(get_session),
) -> WithdrawalRead:
    balance = _balance_data(session, body.executor_id)
    if body.amount < MIN_WITHDRAWAL:
        raise HTTPException(status_code=422, detail="Минимальная сумма вывода 500 рублей")
    if body.amount > balance.available:
        raise HTTPException(status_code=409, detail="Недостаточно средств на балансе")

    withdrawal = Withdrawal(
        executor_id=body.executor_id,
        amount=body.amount,
        status="completed",
        completed_at=utcnow(),
    )
    session.add(withdrawal)
    session.add(
        BalanceTransaction(
            executor_id=body.executor_id,
            type="payout",
            amount=-body.amount,
        )
    )
    session.commit()
    session.refresh(withdrawal)

    await notify(
        body.executor_id,
        "Вывод средств",
        f"Заявка на {body.amount} рублей исполнена.",
    )
    await audit(body.executor_id, "withdrawal", withdrawal.id, f"Вывод {body.amount} рублей")
    return WithdrawalRead.model_validate(withdrawal, from_attributes=True)


@router.get(
    "/withdrawals",
    response_model=list[WithdrawalRead],
    summary="История выводов средств",
)
def list_withdrawals(
    executor_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[WithdrawalRead]:
    statement = select(Withdrawal)
    if executor_id:
        statement = statement.where(Withdrawal.executor_id == executor_id)
    items = session.exec(statement.order_by(Withdrawal.id.desc())).all()
    return [WithdrawalRead.model_validate(item, from_attributes=True) for item in items]
