"""API-шлюз PetCare: агрегирует ответы микросервисов для интерфейса."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, File, Header, HTTPException, Query, UploadFile

from gateway.schemas import (
    AcceptRequest,
    CancelRequest,
    CategoryRequest,
    CompleteRequest,
    DecisionRequest,
    EmailCodeRequest,
    LoginRequest,
    MessageRequest,
    ModerationRequest,
    OfferModerateRequest,
    OfferRequest,
    OrderCheckout,
    PaymentRequest,
    PetRequest,
    RefundRequest,
    RegisterRequest,
    ReviewRequest,
    ServiceRequest,
    TicketRequest,
    VerificationDecisionRequest,
    VerificationRequest,
    WithdrawalRequest,
)
from shared.clients import call, try_call
from shared.config import SERVICE_PORTS

router = APIRouter(prefix="/api", tags=["gateway"])

SERVICE_NAMES = list(SERVICE_PORTS)


@router.get("/health", summary="Состояние микросервисов")
async def health() -> dict:
    async def probe(name: str) -> dict:
        try:
            data = await call(name, "GET", "/health", timeout=2.0)
            return {"name": name, "status": "ok", "details": data}
        except Exception as exc:  # noqa: BLE001 - сводка доступности
            return {"name": name, "status": "down", "error": str(exc)}

    services = await asyncio.gather(*(probe(name) for name in SERVICE_NAMES if name != "gateway"))
    return {"gateway": "ok", "services": services}


@router.post("/auth/register", status_code=201, summary="UC-4. Зарегистрироваться")
async def register(body: RegisterRequest) -> dict:
    return await call("identity", "POST", "/users", json=body.model_dump())


@router.post("/auth/login", summary="UC-4. Войти в систему")
async def login(body: LoginRequest) -> dict:
    return await call("identity", "POST", "/auth/login", json=body.model_dump())


@router.get("/auth/me", summary="Текущий пользователь")
async def auth_me(authorization: str | None = Header(default=None)) -> dict:
    if not authorization:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    return await call(
        "identity", "GET", "/auth/me", headers={"Authorization": authorization}
    )


@router.post("/auth/logout", summary="Выйти из системы")
async def auth_logout(authorization: str | None = Header(default=None)) -> dict:
    if not authorization:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    return await call(
        "identity", "POST", "/auth/logout", headers={"Authorization": authorization}
    )


@router.post("/users/{user_id}/confirm-email", summary="UC-4. Подтвердить почту")
async def confirm_email(user_id: int, body: EmailCodeRequest) -> dict:
    return await call(
        "identity", "POST", f"/users/{user_id}/confirm-email", json=body.model_dump()
    )


@router.get("/users", summary="Список пользователей")
async def users(role: str | None = None) -> list:
    params = {"role": role} if role else None
    return await call("identity", "GET", "/users", params=params)


@router.get("/users/{user_id}", summary="Профиль пользователя")
async def user(user_id: int) -> dict:
    return await call("identity", "GET", f"/users/{user_id}")


@router.get("/users/{user_id}/pets", summary="Питомцы владельца")
async def pets(user_id: int) -> list:
    return await call("identity", "GET", f"/users/{user_id}/pets")


@router.post("/users/{user_id}/pets", status_code=201, summary="Добавить питомца")
async def create_pet(user_id: int, body: PetRequest) -> dict:
    return await call("identity", "POST", f"/users/{user_id}/pets", json=body.model_dump())


@router.get("/catalog", summary="Витрина каталога")
async def catalog() -> list[dict]:
    offers = await call("catalog", "GET", "/catalog")
    users_data = await try_call("identity", "GET", "/users", params={"role": "executor"}) or []
    ratings = await try_call("reviews", "GET", "/ratings") or []
    users_map = {item["id"]: item for item in users_data}
    ratings_map = {item["executor_id"]: item for item in ratings}
    result = []
    for offer in offers:
        executor = users_map.get(offer["executor_id"], {})
        rating = ratings_map.get(offer["executor_id"], {})
        result.append(
            {
                **offer,
                "executor_name": executor.get("full_name", "Исполнитель"),
                "executor_city": executor.get("city", ""),
                "rating": rating.get("avg_rating", 0),
                "review_count": rating.get("review_count", 0),
            }
        )
    return result


@router.get("/catalog/{offer_id}", summary="Карточка предложения")
async def catalog_offer(offer_id: int) -> dict:
    offer = await call("catalog", "GET", f"/executor-services/{offer_id}")
    executor = await try_call("identity", "GET", f"/users/{offer['executor_id']}") or {}
    rating = await try_call("reviews", "GET", f"/ratings/{offer['executor_id']}") or {}
    return {
        **offer,
        "executor_name": executor.get("full_name", "Исполнитель"),
        "executor_city": executor.get("city", ""),
        "rating": rating.get("avg_rating", 0),
        "review_count": rating.get("review_count", 0),
    }


@router.post("/orders", status_code=201, summary="UC-1, UC-2. Оформить и оплатить заказ")
async def checkout(body: OrderCheckout) -> dict:
    order = await call(
        "orders",
        "POST",
        "/orders",
        json={
            "owner_id": body.owner_id,
            "executor_service_id": body.executor_service_id,
            "pet_id": body.pet_id,
            "scheduled_date": str(body.scheduled_date),
            "scheduled_time": str(body.scheduled_time),
            "address": body.address,
            "comment": body.comment,
        },
    )
    payment = None
    if body.pay:
        payment = await call(
            "payments",
            "POST",
            "/payments",
            json={
                "order_id": order["id"],
                "payer_id": body.owner_id,
                "card_number": body.card_number,
                "expiry": body.expiry,
                "cvv": body.cvv,
                "simulate_failure": body.simulate_failure,
            },
        )
        order = await call("orders", "GET", f"/orders/{order['id']}")
    return {"order": order, "payment": payment}


@router.post("/orders/{order_id}/pay", status_code=201, summary="UC-2. Оплатить заказ")
async def pay_order(order_id: int, body: PaymentRequest) -> dict:
    payment = await call(
        "payments",
        "POST",
        "/payments",
        json={
            "order_id": order_id,
            "payer_id": body.payer_id,
            "card_number": body.card_number,
            "expiry": body.expiry,
            "cvv": body.cvv,
            "simulate_failure": body.simulate_failure,
        },
    )
    order = await call("orders", "GET", f"/orders/{order_id}")
    return {"order": order, "payment": payment}


@router.get("/orders", summary="UC-3. Список заказов")
async def orders(
    owner_id: int | None = None,
    executor_id: int | None = None,
    order_status: str | None = Query(default=None, alias="status"),
) -> list:
    params: dict[str, Any] = {}
    if owner_id:
        params["owner_id"] = owner_id
    if executor_id:
        params["executor_id"] = executor_id
    if order_status:
        params["status"] = order_status
    return await call("orders", "GET", "/orders", params=params)


@router.get("/orders/{order_id}", summary="UC-3. Карточка заказа")
async def order_detail(order_id: int) -> dict:
    order = await call("orders", "GET", f"/orders/{order_id}")
    reviews = await try_call("reviews", "GET", "/reviews", params={"order_id": order_id}) or []
    payments = await try_call("payments", "GET", "/payments", params={"order_id": order_id}) or []
    return {
        "order": order,
        "review": reviews[0] if reviews else None,
        "payments": payments,
    }


@router.post("/orders/{order_id}/accept", summary="UC-7. Принять заказ")
async def accept_order(order_id: int, body: AcceptRequest) -> dict:
    return await call("orders", "POST", f"/orders/{order_id}/accept", json=body.model_dump())


@router.post("/orders/{order_id}/complete", summary="UC-8. Отметить выполнение")
async def complete_order(order_id: int, body: CompleteRequest) -> dict:
    return await call("orders", "POST", f"/orders/{order_id}/complete", json=body.model_dump())


@router.post("/orders/{order_id}/cancel", summary="Отменить заказ")
async def cancel_order(order_id: int, body: CancelRequest) -> dict:
    return await call("orders", "POST", f"/orders/{order_id}/cancel", json=body.model_dump())


@router.post("/reviews", status_code=201, summary="UC-5. Оставить отзыв")
async def create_review(body: ReviewRequest) -> dict:
    return await call("reviews", "POST", "/reviews", json=body.model_dump())


@router.get("/reviews", summary="Список отзывов")
async def reviews(
    executor_id: int | None = None,
    order_id: int | None = None,
) -> list:
    params = {}
    if executor_id:
        params["executor_id"] = executor_id
    if order_id:
        params["order_id"] = order_id
    return await call("reviews", "GET", "/reviews", params=params or None)


@router.get("/balance/{executor_id}", summary="UC-11. Баланс исполнителя")
async def balance(executor_id: int) -> dict:
    return await call("payments", "GET", f"/balance/{executor_id}")


@router.post("/withdrawals", status_code=201, summary="UC-11. Вывод средств")
async def create_withdrawal(body: WithdrawalRequest) -> dict:
    return await call("payments", "POST", "/withdrawals", json=body.model_dump())


@router.get("/withdrawals", summary="История выводов")
async def withdrawals(executor_id: int | None = None) -> list:
    params = {"executor_id": executor_id} if executor_id else None
    return await call("payments", "GET", "/withdrawals", params=params)


@router.post("/refunds", status_code=201, summary="UC-12. Исполнить возврат")
async def create_refund(body: RefundRequest) -> dict:
    return await call("payments", "POST", "/refunds", json=body.model_dump())


@router.get("/refunds", summary="История возвратов")
async def refunds(order_id: int | None = None) -> list:
    params = {"order_id": order_id} if order_id else None
    return await call("payments", "GET", "/refunds", params=params)


@router.post("/verification", status_code=201, summary="UC-9. Пройти верификацию")
async def verification(body: VerificationRequest) -> dict:
    return await call("identity", "POST", "/verification", json=body.model_dump())


@router.get("/verification", summary="Очередь верификации")
async def verification_queue(status: str | None = None) -> list:
    params = {"status": status} if status else None
    return await call("identity", "GET", "/verification", params=params)


@router.post("/verification/{request_id}/decision", summary="UC-16. Верифицировать исполнителя")
async def verification_decision(request_id: int, body: VerificationDecisionRequest) -> dict:
    return await call(
        "identity",
        "POST",
        f"/verification/{request_id}/decision",
        json=body.model_dump(),
    )


@router.get("/verification/status/{executor_id}", summary="Статус верификации")
async def verification_status(executor_id: int) -> dict:
    return await call("identity", "GET", f"/verification/status/{executor_id}")


@router.post("/moderation", status_code=201, summary="UC-15. Модерация пользователя")
async def moderation(body: ModerationRequest) -> dict:
    return await call("identity", "POST", "/moderation", json=body.model_dump())


@router.get("/categories", summary="UC-14. Категории услуг")
async def categories() -> list:
    return await call("catalog", "GET", "/categories")


@router.post("/categories", status_code=201, summary="UC-14. Добавить категорию")
async def create_category(body: CategoryRequest) -> dict:
    return await call("catalog", "POST", "/categories", json=body.model_dump())


@router.get("/services", summary="UC-14. Справочник услуг")
async def services(category_id: int | None = None) -> list:
    params = {"category_id": category_id} if category_id else None
    return await call("catalog", "GET", "/services", params=params)


@router.post("/services", status_code=201, summary="UC-14. Добавить услугу")
async def create_service(body: ServiceRequest) -> dict:
    return await call("catalog", "POST", "/services", json=body.model_dump())


@router.get("/executor-services", summary="UC-10. Услуги исполнителя")
async def executor_services(executor_id: int | None = None) -> list:
    params = {"executor_id": executor_id} if executor_id else None
    return await call("catalog", "GET", "/executor-services", params=params)


@router.post("/executor-services", status_code=201, summary="UC-10. Добавить услугу")
async def create_executor_service(body: OfferRequest) -> dict:
    return await call("catalog", "POST", "/executor-services", json=body.model_dump())


@router.post("/executor-services/{offer_id}/moderate", summary="UC-10. Модерация цены")
async def moderate_executor_service(offer_id: int, body: OfferModerateRequest) -> dict:
    return await call(
        "catalog",
        "POST",
        f"/executor-services/{offer_id}/moderate",
        json=body.model_dump(),
    )


@router.post("/support/tickets", status_code=201, summary="UC-6. Обратиться в поддержку")
async def create_ticket(body: TicketRequest) -> dict:
    return await call("support", "POST", "/tickets", json=body.model_dump())


@router.get("/support/tickets", summary="Очередь обращений")
async def tickets(
    category: str | None = None,
    ticket_status: str | None = Query(default=None, alias="status"),
) -> list:
    params = {}
    if category:
        params["category"] = category
    if ticket_status:
        params["status"] = ticket_status
    return await call("support", "GET", "/tickets", params=params or None)


@router.get("/support/tickets/{ticket_id}", summary="Карточка обращения")
async def ticket(ticket_id: int) -> dict:
    return await call("support", "GET", f"/tickets/{ticket_id}")


@router.post("/support/tickets/{ticket_id}/messages", status_code=201, summary="Ответ в обращении")
async def ticket_message(ticket_id: int, body: MessageRequest) -> dict:
    return await call(
        "support", "POST", f"/tickets/{ticket_id}/messages", json=body.model_dump()
    )


@router.post(
    "/support/tickets/{ticket_id}/attachments",
    status_code=201,
    summary="UC-6. Прикрепить файл",
)
async def ticket_attachment(
    ticket_id: int,
    file: UploadFile = File(...),
) -> dict:
    content = await file.read()
    return await call(
        "support",
        "POST",
        f"/tickets/{ticket_id}/attachments",
        files={
            "file": (
                file.filename or "file.png",
                content,
                file.content_type or "application/octet-stream",
            )
        },
    )


@router.post("/support/tickets/{ticket_id}/decisions", summary="Решение по обращению")
async def ticket_decision(ticket_id: int, body: DecisionRequest) -> dict:
    return await call(
        "support", "POST", f"/tickets/{ticket_id}/decisions", json=body.model_dump()
    )


@router.get("/notifications/{user_id}", summary="Уведомления пользователя")
async def notifications(user_id: int) -> list:
    return await call("notifications", "GET", "/notifications", params={"user_id": user_id})


@router.get("/audit", summary="Журнал действий")
async def audit_log(limit: int = 50) -> list:
    return await call("audit", "GET", "/audit", params={"limit": limit})
