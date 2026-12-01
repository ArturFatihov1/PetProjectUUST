"""Сквозной дымовой тест всех вариантов использования PetCare.

Запускать при работающих сервисах:
    python scripts/smoke_test.py
"""

from __future__ import annotations

import base64
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8080"
RESULTS: list[dict] = []


@dataclass
class State:
    owner_id: int = 0
    executor_id: int = 0
    verification_id: int = 0
    order_id: int = 0
    order_number: int = 0
    failed_order_id: int = 0
    ticket_id: int = 0
    dispute_id: int = 0
    access_token: str = ""
    notes: list[str] = field(default_factory=list)


def check(
    method: str,
    path: str,
    expected: int | tuple[int, ...],
    *,
    json_body: dict | None = None,
    files: dict | None = None,
    headers: dict[str, str] | None = None,
    label: str = "",
    state: State | None = None,
) -> requests.Response:
    url = BASE + path
    response = requests.request(
        method,
        url,
        json=json_body,
        files=files,
        headers=headers,
        timeout=45,
    )
    expected_tuple = expected if isinstance(expected, tuple) else (expected,)
    ok = response.status_code in expected_tuple
    RESULTS.append(
        {
            "method": method,
            "path": path,
            "expected": list(expected_tuple),
            "actual": response.status_code,
            "ok": ok,
            "label": label,
        }
    )
    mark = "PASS" if ok else "FAIL"
    print(f"{mark}  {method:6} {path:45} {response.status_code}  {label}")
    if not ok:
        print(f"      ожидалось {expected_tuple}, тело: {response.text[:500]}")
    if state is not None and ok:
        try:
            data = response.json()
        except ValueError:
            data = {}
        if isinstance(data, dict):
            if data.get("id") and "order" not in path and "ticket" not in path:
                pass
    return response


def data(response: requests.Response) -> dict | list:
    try:
        return response.json()
    except ValueError:
        return {}


def main() -> None:
    state = State()

    print("== Проверка доступности ==")
    health = data(check("GET", "/api/health", 200, label="сводка сервисов"))
    services = health.get("services", []) if isinstance(health, dict) else []
    if any(item.get("status") != "ok" for item in services):
        print("Не все сервисы доступны, тест остановлен.")
        raise SystemExit(1)

    print("\n== К1. Регистрация, верификация, модерация ==")
    owner = data(
        check(
            "POST",
            "/api/auth/register",
            201,
            json_body={
                "email": "test.owner@petcare.ru",
                "password": "testpass123",
                "role": "owner",
                "full_name": "Тестовый Владелец",
                "city": "Уфа",
            },
            label="UC-4 регистрация владельца",
        )
    )
    state.owner_id = owner["id"]
    check("POST", f"/api/users/{state.owner_id}/confirm-email", 200, json_body={"code": "1234"}, label="UC-4 подтверждение почты")
    login = data(
        check(
            "POST",
            "/api/auth/login",
            200,
            json_body={"email": "test.owner@petcare.ru", "password": "testpass123"},
            label="UC-4 вход",
        )
    )
    state.access_token = login.get("access_token", "")
    check(
        "GET",
        "/api/auth/me",
        200,
        headers={"Authorization": f"Bearer {state.access_token}"},
        label="UC-4 профиль по токену",
    )
    check("GET", "/api/auth/me", 401, label="UC-4 запрос без токена")
    check("POST", "/api/auth/register", 409, json_body={"email": "test.owner@petcare.ru", "password": "testpass123", "role": "owner", "full_name": "Дубликат", "city": "Уфа"}, label="UC-4 занятый адрес")
    check("POST", "/api/auth/login", 401, json_body={"email": "test.owner@petcare.ru", "password": "wrongpass"}, label="UC-4 неверный пароль")
    check(
        "POST",
        "/api/auth/logout",
        200,
        headers={"Authorization": f"Bearer {state.access_token}"},
        label="UC-4 выход из системы",
    )
    check(
        "GET",
        "/api/auth/me",
        401,
        headers={"Authorization": f"Bearer {state.access_token}"},
        label="UC-4 отозванный токен",
    )

    executor = data(
        check(
            "POST",
            "/api/auth/register",
            201,
            json_body={
                "email": "test.executor@petcare.ru",
                "password": "testpass123",
                "role": "executor",
                "full_name": "Тестовый Исполнитель",
                "city": "Уфа",
            },
            label="UC-4 регистрация исполнителя",
        )
    )
    state.executor_id = executor["id"]
    check("POST", f"/api/users/{state.executor_id}/confirm-email", 200, json_body={"code": "1234"}, label="UC-4 подтверждение почты исполнителя")
    verification = data(
        check(
            "POST",
            "/api/verification",
            201,
            json_body={
                "executor_id": state.executor_id,
                "document_type": "passport",
                "document_ref": "Паспорт 80 99 000001",
                "experience": "4 года выгула собак",
            },
            label="UC-9 заявка на верификацию",
        )
    )
    state.verification_id = verification["id"]
    check(
        "POST",
        f"/api/verification/{state.verification_id}/decision",
        200,
        json_body={"admin_id": 3, "status": "approved"},
        label="UC-16 подтверждение верификации",
    )
    check("GET", f"/api/verification/status/{state.executor_id}", 200, label="UC-16 статус верификации")

    print("\n== К2. Каталог и услуги ==")
    offer_ids = []
    for index, service_id in enumerate((1, 2, 3, 4)):
        offer = data(
            check(
                "POST",
                "/api/executor-services",
                201,
                json_body={
                    "executor_id": state.executor_id,
                    "service_id": service_id,
                    "price": 900 + index * 50,
                    "description": f"Тестовое предложение {index + 1}",
                },
                label=f"UC-10 услуга {index + 1}",
            )
        )
        offer_ids.append(offer["id"])
        check(
            "POST",
            f"/api/executor-services/{offer['id']}/moderate",
            200,
            json_body={"admin_id": 3, "status": "active"},
            label=f"UC-10 модерация услуги {index + 1}",
        )
    fifth = data(
        check(
            "POST",
            "/api/executor-services",
            201,
            json_body={"executor_id": state.executor_id, "service_id": 5, "price": 1000},
            label="UC-10 пятая активная услуга",
        )
    )
    check(
        "POST",
        f"/api/executor-services/{fifth['id']}/moderate",
        200,
        json_body={"admin_id": 3, "status": "active"},
        label="UC-10 модерация пятой услуги",
    )
    check(
        "POST",
        "/api/executor-services",
        409,
        json_body={"executor_id": state.executor_id, "service_id": 6, "price": 1000},
        label="UC-10 лимит пяти услуг",
    )
    check(
        "POST",
        "/api/executor-services",
        422,
        json_body={"executor_id": state.executor_id, "service_id": 6, "price": 40},
        label="UC-10 цена ниже 50 рублей",
    )
    check(
        "POST",
        "/api/executor-services",
        409,
        json_body={"executor_id": 7, "service_id": 6, "price": 1000},
        label="UC-10 неверифицированный исполнитель",
    )
    category = data(
        check(
            "POST",
            "/api/categories",
            201,
            json_body={"admin_id": 3, "name": "Тестовая категория"},
            label="UC-14 новая категория",
        )
    )
    check(
        "POST",
        "/api/services",
        201,
        json_body={
            "admin_id": 3,
            "category_id": category["id"],
            "name": "Тестовая услуга",
            "base_price": 700,
        },
        label="UC-14 новая услуга",
    )
    check(
        "POST",
        "/api/categories",
        409,
        json_body={"admin_id": 3, "name": "Тестовая категория"},
        label="UC-14 дубликат категории",
    )

    print("\n== К3. Заказ, оплата, принятие, выполнение ==")
    checkout = data(
        check(
            "POST",
            "/api/orders",
            201,
            json_body={
                "owner_id": 1,
                "executor_service_id": 1,
                "pet_id": 1,
                "scheduled_date": "2026-11-27",
                "scheduled_time": "10:00:00",
                "address": "Уфа, ул. Тестовая, 1",
                "comment": "Сквозной тест",
                "pay": True,
                "card_number": "4242 4242 4242 4242",
                "expiry": "12/29",
                "cvv": "123",
            },
            label="UC-1, UC-2 заказ и оплата",
        )
    )
    order = checkout["order"]
    payment = checkout["payment"]
    state.order_id = order["id"]
    state.order_number = order["number"]
    print(f"      заказ №{order['number']}, сумма {order['total']}, платёж {payment['status']}")
    if payment["status"] != "succeeded" or order["status"] != "paid":
        RESULTS.append({"method": "CHECK", "path": "order paid", "expected": ["paid"], "actual": [order["status"]], "ok": False, "label": "статус оплаты"})

    failed_checkout = data(
        check(
            "POST",
            "/api/orders",
            201,
            json_body={
                "owner_id": 1,
                "executor_service_id": 1,
                "pet_id": 1,
                "scheduled_date": "2026-11-28",
                "scheduled_time": "11:00:00",
                "address": "Уфа, ул. Тестовая, 2",
                "pay": False,
            },
            label="UC-1 черновик заказа без оплаты",
        )
    )
    state.failed_order_id = failed_checkout["order"]["id"]
    failed_payment = data(
        check(
            "POST",
            f"/api/orders/{state.failed_order_id}/pay",
            201,
            json_body={
                "payer_id": 1,
                "card_number": "4242 4242 4242 0000",
                "expiry": "12/29",
                "cvv": "123",
            },
            label="UC-2 отказ платёжного шлюза",
        )
    )
    if failed_payment.get("payment", {}).get("status") != "failed":
        RESULTS.append({"method": "CHECK", "path": "payment failed", "expected": ["failed"], "actual": [failed_payment.get("payment", {}).get("status")], "ok": False, "label": "статус отказа"})
    check(
        "POST",
        f"/api/orders/{state.failed_order_id}/pay",
        201,
        json_body={
            "payer_id": 1,
            "card_number": "4242 4242 4242 4242",
            "expiry": "12/29",
            "cvv": "123",
        },
        label="UC-2 повторная оплата",
    )

    check("GET", "/api/orders?owner_id=1", 200, label="UC-3 список заказов")
    detail = data(check("GET", f"/api/orders/{state.order_id}", 200, label="UC-3 карточка заказа"))
    if len(detail.get("order", {}).get("history", [])) < 2:
        RESULTS.append({"method": "CHECK", "path": "order history", "expected": [">=2"], "actual": [len(detail.get("order", {}).get("history", []))], "ok": False, "label": "история статусов"})
    check("POST", f"/api/orders/{state.order_id}/accept", 200, json_body={"executor_id": 2}, label="UC-7 принятие заказа")
    completed = data(check("POST", f"/api/orders/{state.order_id}/complete", 200, json_body={"executor_id": 2}, label="UC-8 выполнение заказа"))
    if completed.get("status") != "completed":
        RESULTS.append({"method": "CHECK", "path": "order completed", "expected": ["completed"], "actual": [completed.get("status")], "ok": False, "label": "статус выполнения"})
    balance = data(check("GET", "/api/balance/2", 200, label="UC-8 начисление на баланс"))
    print(f"      баланс исполнителя: {balance.get('available')}")

    print("\n== К5. Отзыв и рейтинг ==")
    check(
        "POST",
        "/api/reviews",
        201,
        json_body={"order_id": state.order_id, "author_id": 1, "rating": 5, "text": "Тестовый отзыв после выполнения."},
        label="UC-5 отзыв",
    )
    check(
        "POST",
        "/api/reviews",
        409,
        json_body={"order_id": state.order_id, "author_id": 1, "rating": 4, "text": "Повторный отзыв."},
        label="UC-5 повторный отзыв",
    )
    rating = data(check("GET", "/api/catalog", 200, label="К5 рейтинг в каталоге"))
    if isinstance(rating, list):
        marat = next((item for item in rating if item["executor_id"] == 2), {})
        print(f"      рейтинг Марата: {marat.get('rating')} по {marat.get('review_count')} отзывам")

    print("\n== К6. Поддержка, возврат, спор ==")
    ticket = data(
        check(
            "POST",
            "/api/support/tickets",
            201,
            json_body={
                "category": "refund",
                "author_id": 1,
                "order_id": state.order_id,
                "subject": "Тестовый возврат",
                "body": "Прошу вернуть средства по тестовому заказу.",
            },
            label="UC-6 обращение на возврат",
        )
    )
    state.ticket_id = ticket["id"]
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    check(
        "POST",
        f"/api/support/tickets/{state.ticket_id}/attachments",
        201,
        files={"file": ("screenshot.png", png, "image/png")},
        label="UC-6 вложение PNG",
    )
    decision = data(
        check(
            "POST",
            f"/api/support/tickets/{state.ticket_id}/decisions",
            200,
            json_body={"support_id": 4, "type": "full_refund", "comment": "Возврат одобрен."},
            label="UC-12 полный возврат",
        )
    )
    print(f"      обращение {ticket['code']}, статус {decision.get('status')}")
    check("GET", f"/api/support/tickets/{state.ticket_id}", 200, label="UC-12 карточка обращения")

    dispute = data(
        check(
            "POST",
            "/api/support/tickets",
            201,
            json_body={
                "category": "dispute",
                "author_id": 1,
                "order_id": 2,
                "subject": "Тестовый спор",
                "body": "Проверка сценария эскалации спора.",
            },
            label="UC-13 спор",
        )
    )
    state.dispute_id = dispute["id"]
    check(
        "POST",
        f"/api/support/tickets/{state.dispute_id}/messages",
        201,
        json_body={"author_id": 4, "body": "Изучаю обстоятельства спора."},
        label="UC-13 переписка",
    )
    check(
        "POST",
        f"/api/support/tickets/{state.dispute_id}/decisions",
        200,
        json_body={"support_id": 4, "type": "escalation", "comment": "Передано старшему специалисту."},
        label="UC-13 эскалация",
    )
    check(
        "POST",
        f"/api/support/tickets/{state.dispute_id}/decisions",
        200,
        json_body={"support_id": 4, "type": "rejection", "comment": "Оснований для возврата нет."},
        label="UC-13 отказ по спору",
    )

    print("\n== К4. Вывод средств ==")
    before = data(check("GET", "/api/balance/2", 200, label="баланс до вывода"))
    check("POST", "/api/withdrawals", 201, json_body={"executor_id": 2, "amount": 500}, label="UC-11 вывод 500 рублей")
    after = data(check("GET", "/api/balance/2", 200, label="баланс после вывода"))
    print(f"      было {before.get('available')}, стало {after.get('available')}")
    check("POST", "/api/withdrawals", 422, json_body={"executor_id": 2, "amount": 100}, label="UC-11 сумма ниже минимума")
    check("POST", "/api/refunds", 422, json_body={"order_id": 3, "type": "partial", "amount": 1250, "reason": "Проверка ограничения"}, label="UC-12 частичный возврат не больше платежа")

    print("\n== К1. Модерация ==")
    check("POST", "/api/moderation", 201, json_body={"user_id": state.owner_id, "action": "warning", "reason": "Тестовое предупреждение", "admin_id": 3}, label="UC-15 предупреждение")
    check("POST", "/api/moderation", 409, json_body={"user_id": 3, "action": "block", "reason": "Проверка защиты", "admin_id": 3}, label="UC-15 защита администратора")

    print("\n== Сквозные сервисы ==")
    check("GET", "/api/notifications/1", 200, label="уведомления")
    check("GET", "/api/audit", 200, label="журнал действий")

    passed = sum(1 for item in RESULTS if item["ok"])
    failed = len(RESULTS) - passed
    print(f"\nИтого: {passed} успешных проверок, {failed} ошибок.")
    output = Path(__file__).resolve().parent.parent / "figures" / "smoke_results.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    text_lines = [
        f"{'PASS' if item['ok'] else 'FAIL'}  {item['method']:6} {item['path']:45} "
        f"{item['actual']}  {item['label']}"
        for item in RESULTS
    ]
    text_lines.append("")
    text_lines.append(f"Итого: {passed} успешных проверок, {failed} ошибок.")
    (output.parent / "smoke_output.txt").write_text("\n".join(text_lines), encoding="utf-8")
    print(f"Результаты сохранены в {output}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
