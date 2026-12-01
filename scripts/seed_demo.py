"""Заполнение баз микросервисов демонстрационными данными PetCare.

Скрипт создаёт те же таблицы, что и сервисы, и вставляет согласованный набор
записей: пользователей, каталог, заказы, платежи, отзывы и обращения.
Запускать при остановленных сервисах: python scripts/seed_demo.py --reset
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Скрипт формирует исходный набор SQLite. Перенос в PostgreSQL выполняет
# scripts/migrate_to_postgres.py, поэтому режим подключения задаётся явно.
os.environ["PETCARE_DB_BACKEND"] = "sqlite"

from shared.config import DATA_DIR, UPLOAD_DIR  # noqa: E402
from shared.security import hash_password  # noqa: E402

SERVICES = (
    "identity",
    "catalog",
    "orders",
    "payments",
    "reviews",
    "support",
    "notifications",
    "audit",
)
PASSWORD = "petcare123"


def dt(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M:%S")


def recreate_databases() -> None:
    for path in DATA_DIR.glob("*.db*"):
        path.unlink(missing_ok=True)
    for path in UPLOAD_DIR.glob("*"):
        if path.is_file():
            path.unlink(missing_ok=True)
    for name in SERVICES:
        code = (
            f"from services.{name}.database import init_db; init_db()"
        )
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)
    (DATA_DIR / "uploads").mkdir(parents=True, exist_ok=True)


def seed_identity() -> None:
    password = hash_password(PASSWORD)
    users = [
        (1, "anna@petcare.ru", password, "owner", "Анна Фатихова", "Уфа", "active", 1, dt("2026-10-01T09:00:00")),
        (2, "marat@petcare.ru", password, "executor", "Марат Сафин", "Уфа", "active", 1, dt("2026-10-02T10:00:00")),
        (3, "dina@petcare.ru", password, "admin", "Дина Ахметова", "Уфа", "active", 1, dt("2026-10-03T11:00:00")),
        (4, "ildar@petcare.ru", password, "support", "Ильдар Хуснутдинов", "Уфа", "active", 1, dt("2026-10-04T12:00:00")),
        (5, "rinat@petcare.ru", password, "executor", "Ринат Галиев", "Уфа", "warned", 1, dt("2026-10-05T13:00:00")),
        (6, "guzel@petcare.ru", password, "owner", "Гузель Сафина", "Уфа", "active", 1, dt("2026-10-06T14:00:00")),
        (7, "aigul@petcare.ru", password, "executor", "Айгуль Нуриева", "Уфа", "active", 1, dt("2026-10-07T15:00:00")),
    ]
    pets = [
        (1, 1, "Чипси", "хаски", "4 года, активная, любит длинные прогулки"),
        (2, 1, "Мурка", "кошка", "2 года, стерилизована"),
        (3, 6, "Бим", "лабрадор", "3 года, спокойный"),
    ]
    verification = [
        (1, 2, "passport", "Паспорт 80 12 345678", "5 лет выгула собак", "approved",
         dt("2026-10-10T09:00:00"), dt("2026-10-11T10:00:00"), 3, None),
        (2, 5, "certificate", "Сертификат грумера 2023-118", "3 года груминга", "rejected",
         dt("2026-10-12T09:00:00"), dt("2026-10-13T10:00:00"), 3, "Документ не читается"),
        (3, 5, "passport", "Паспорт 80 14 778899", "3 года груминга", "pending",
         dt("2026-11-20T09:00:00"), None, None, None),
        (4, 7, "passport", "Паспорт 80 15 112233", "2 года дрессировки", "pending",
         dt("2026-11-21T09:00:00"), None, None, None),
    ]
    moderation = [
        (1, 5, "warning", "Жалоба на качество услуги", 3, dt("2026-11-16T12:00:00")),
    ]
    with sqlite3.connect(DATA_DIR / "identity.db") as conn:
        conn.executemany("INSERT INTO users VALUES (?,?,?,?,?,?,?,?,?)", users)
        conn.executemany("INSERT INTO pets VALUES (?,?,?,?,?)", pets)
        conn.executemany(
            "INSERT INTO verification_requests VALUES (?,?,?,?,?,?,?,?,?,?)",
            verification,
        )
        conn.executemany(
            "INSERT INTO moderation_actions VALUES (?,?,?,?,?,?)", moderation
        )


def seed_catalog() -> None:
    categories = [
        (1, "Выгул", "active"),
        (2, "Груминг", "active"),
        (3, "Дрессировка", "active"),
        (4, "Ветпомощь", "active"),
    ]
    services = [
        (1, 1, "Выгул 30 минут", 500, "active", dt("2026-10-01T09:00:00")),
        (2, 1, "Выгул 1 час", 800, "active", dt("2026-10-01T09:00:00")),
        (3, 2, "Груминг кошки", 1500, "active", dt("2026-10-01T09:00:00")),
        (4, 2, "Стрижка когтей", 600, "active", dt("2026-10-01T09:00:00")),
        (5, 3, "Дрессировка щенка", 1200, "active", dt("2026-10-01T09:00:00")),
        (6, 3, "Коррекция поведения", 1800, "active", dt("2026-10-01T09:00:00")),
        (7, 4, "Ветеринарный осмотр", 1000, "active", dt("2026-10-01T09:00:00")),
        (8, 4, "Вакцинация", 1400, "archive", dt("2026-10-01T09:00:00")),
    ]
    offers = [
        (1, 2, 2, 1000, "Прогулка 60 минут, фотоотчёт и маршрут", 1, "active", dt("2026-10-11T11:00:00")),
        (2, 2, 5, 1200, "Занятие с щенком 45 минут", 1, "active", dt("2026-10-11T11:10:00")),
        (3, 2, 7, 1000, "Осмотр питомца на дому", 1, "active", dt("2026-10-11T11:20:00")),
        (4, 5, 1, 600, "Выгул 30 минут в центре Уфы", 1, "active", dt("2026-10-14T11:00:00")),
        (5, 5, 4, 700, "Стрижка когтей с осмотром лап", 1, "moderation", dt("2026-11-19T11:00:00")),
    ]
    with sqlite3.connect(DATA_DIR / "catalog.db") as conn:
        conn.executemany("INSERT INTO categories VALUES (?,?,?)", categories)
        conn.executemany("INSERT INTO services VALUES (?,?,?,?,?,?)", services)
        conn.executemany("INSERT INTO executor_services VALUES (?,?,?,?,?,?,?,?)", offers)


def seed_orders() -> None:
    orders = [
        (1, 127, 6, 2, 2, 1, 3, "2026-11-15", "10:00:00", "Уфа, ул. Ленина, 12", "Позвонить за 15 минут", 1000, 50, 1050, "completed", dt("2026-11-14T18:00:00"), dt("2026-11-15T11:00:00")),
        (2, 128, 1, 2, 2, 1, 1, "2026-11-18", "18:30:00", "Уфа, ул. Комсомольская, 45", "Чипси боится громких звуков", 1000, 50, 1050, "completed", dt("2026-11-17T09:30:00"), dt("2026-11-18T19:30:00")),
        (3, 129, 1, 2, 5, 2, 2, "2026-11-24", "12:00:00", "Уфа, ул. Комсомольская, 45", "Первое занятие", 1200, 50, 1250, "paid", dt("2026-11-20T10:00:00"), dt("2026-11-20T10:05:00")),
        (4, 130, 6, 5, 1, 4, 3, "2026-11-23", "09:00:00", "Уфа, ул. Ленина, 12", "Выгул утром", 600, 50, 650, "in_work", dt("2026-11-21T20:00:00"), dt("2026-11-22T08:00:00")),
    ]
    history = [
        (1, 1, None, "created", 6, dt("2026-11-14T18:00:00")),
        (2, 1, "created", "paid", 6, dt("2026-11-14T18:05:00")),
        (3, 1, "paid", "in_work", 2, dt("2026-11-15T09:00:00")),
        (4, 1, "in_work", "completed", 2, dt("2026-11-15T11:00:00")),
        (5, 2, None, "created", 1, dt("2026-11-17T09:30:00")),
        (6, 2, "created", "paid", 1, dt("2026-11-17T09:35:00")),
        (7, 2, "paid", "in_work", 2, dt("2026-11-18T17:00:00")),
        (8, 2, "in_work", "completed", 2, dt("2026-11-18T19:30:00")),
        (9, 3, None, "created", 1, dt("2026-11-20T10:00:00")),
        (10, 3, "created", "paid", 1, dt("2026-11-20T10:05:00")),
        (11, 4, None, "created", 6, dt("2026-11-21T20:00:00")),
        (12, 4, "created", "paid", 6, dt("2026-11-21T20:05:00")),
        (13, 4, "paid", "in_work", 5, dt("2026-11-22T08:00:00")),
    ]
    drafts = [
        (1, 1, 2, 1, 1, "2026-11-26", "19:00:00", "Уфа, ул. Комсомольская, 45", "Черновик новой прогулки", dt("2026-11-21T21:00:00")),
    ]
    with sqlite3.connect(DATA_DIR / "orders.db") as conn:
        conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", orders)
        conn.executemany(
            "INSERT INTO order_status_history VALUES (?,?,?,?,?,?)", history
        )
        conn.executemany("INSERT INTO order_drafts VALUES (?,?,?,?,?,?,?,?,?,?)", drafts)


def seed_payments() -> None:
    payments = [
        (1, 1, 6, "**** **** **** 4242", 1050, "succeeded", "GW-7A1B2C3D4E", None, dt("2026-11-14T18:05:00")),
        (2, 2, 1, "**** **** **** 4242", 1050, "succeeded", "GW-8F2C4A6B1D", None, dt("2026-11-17T09:35:00")),
        (3, 3, 1, "**** **** **** 4242", 1250, "succeeded", "GW-9D3E5B7C2F", None, dt("2026-11-20T10:05:00")),
        (4, 4, 6, "**** **** **** 4242", 650, "succeeded", "GW-A4B5C6D7E8", None, dt("2026-11-21T20:05:00")),
    ]
    withdrawals = [
        (1, 2, 5000, "completed", dt("2026-11-10T10:00:00"), dt("2026-11-12T10:00:00")),
    ]
    balance = [
        (1, 2, None, "accrual", 15400, dt("2026-11-01T09:00:00")),
        (2, 2, 1, "accrual", 1000, dt("2026-11-15T11:00:00")),
        (3, 2, 2, "accrual", 1000, dt("2026-11-18T19:30:00")),
        (4, 2, None, "payout", -5000, dt("2026-11-12T10:00:00")),
        (5, 5, 4, "accrual", 600, dt("2026-11-22T08:00:00")),
    ]
    with sqlite3.connect(DATA_DIR / "payments.db") as conn:
        conn.executemany("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?,?)", payments)
        conn.executemany("INSERT INTO withdrawals VALUES (?,?,?,?,?,?)", withdrawals)
        conn.executemany(
            "INSERT INTO balance_transactions VALUES (?,?,?,?,?,?)", balance
        )


def seed_reviews() -> None:
    reviews = [
        (1, 1, 6, 2, 4, "Аккуратно выгулял Бима, пришёл вовремя.", dt("2026-11-15T12:00:00")),
        (2, 2, 1, 2, 5, "Марат быстро нашёл общий язык с Чипси, присылал фото.", dt("2026-11-18T20:00:00")),
    ]
    ratings = [
        (2, 4.5, 2, dt("2026-11-18T20:00:00")),
    ]
    with sqlite3.connect(DATA_DIR / "reviews.db") as conn:
        conn.executemany("INSERT INTO reviews VALUES (?,?,?,?,?,?,?)", reviews)
        conn.executemany("INSERT INTO executor_ratings VALUES (?,?,?,?)", ratings)


def seed_support() -> None:
    tickets = [
        (1, "T-339", "dispute", 1, 2, "Спор по качеству выгула", "Исполнитель опоздал на 30 минут, прошу разобраться.", "in_work", dt("2026-11-19T09:15:00"), dt("2026-11-23T09:15:00")),
        (2, "T-340", "refund", 6, 1, "Возврат за отменённую прогулку", "Прогулка не состоялась, прошу вернуть средства.", "new", dt("2026-11-18T14:00:00"), dt("2026-11-19T14:00:00")),
        (3, "T-341", "other", 1, None, "Не приходит письмо", "Не получаю уведомления о статусе заказа.", "new", dt("2026-11-21T16:00:00"), dt("2026-11-24T16:00:00")),
    ]
    messages = [
        (1, 1, 1, "Исполнитель опоздал, но прогулка состоялась. Прошу учесть это в решении.", dt("2026-11-19T09:20:00")),
        (2, 1, 4, "Проверяю историю заказа №128 и время выхода исполнителя.", dt("2026-11-19T10:05:00")),
        (3, 2, 6, "Заказ №127 не был выполнен, прошу оформить возврат.", dt("2026-11-18T14:10:00")),
    ]
    with sqlite3.connect(DATA_DIR / "support.db") as conn:
        conn.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?)", tickets)
        conn.executemany(
            "INSERT INTO ticket_messages VALUES (?,?,?,?,?)", messages
        )


def seed_platform() -> None:
    notifications = [
        (1, 1, "Добро пожаловать", "Добро пожаловать в PetCare.", "sent", dt("2026-10-01T09:05:00"), dt("2026-10-01T09:05:00")),
        (2, 1, "Оплата получена", "Заказ №128 оплачен на сумму 1050 рублей.", "sent", dt("2026-11-17T09:35:00"), dt("2026-11-17T09:35:00")),
        (3, 2, "Новый заказ", "Поступил заказ №129 на услугу «Дрессировка щенка».", "sent", dt("2026-11-20T10:05:00"), dt("2026-11-20T10:05:00")),
        (4, 1, "Заказ выполнен", "Заказ №128 завершён. Оставьте отзыв.", "sent", dt("2026-11-18T19:30:00"), dt("2026-11-18T19:30:00")),
        (5, 1, "Обращение зарегистрировано", "Обращение T-339 принято.", "sent", dt("2026-11-19T09:15:00"), dt("2026-11-19T09:15:00")),
    ]
    audit = [
        (1, dt("2026-10-01T09:00:00"), 1, "user", 1, "Зарегистрирован пользователь anna@petcare.ru"),
        (2, dt("2026-11-15T11:00:00"), 2, "order", 1, "Заказ №127 завершён"),
        (3, dt("2026-11-17T09:35:00"), 1, "order", 2, "Оплачен заказ №128"),
        (4, dt("2026-11-18T19:30:00"), 2, "order", 2, "Заказ №128 завершён"),
        (5, dt("2026-11-19T09:15:00"), 1, "ticket", 1, "Создано обращение T-339"),
        (6, dt("2026-11-19T10:05:00"), 4, "ticket", 1, "Сообщение по обращению T-339"),
        (7, dt("2026-11-20T12:00:00"), 3, "verification_request", 1, "Решение по верификации: approved"),
    ]
    with sqlite3.connect(DATA_DIR / "notifications.db") as conn:
        conn.executemany("INSERT INTO notifications VALUES (?,?,?,?,?,?,?)", notifications)
    with sqlite3.connect(DATA_DIR / "audit.db") as conn:
        conn.executemany("INSERT INTO audit_log VALUES (?,?,?,?,?,?)", audit)


def verify() -> None:
    expected = {
        "identity.db": (("users", 7), ("pets", 3), ("verification_requests", 4)),
        "catalog.db": (("categories", 4), ("services", 8), ("executor_services", 5)),
        "orders.db": (("orders", 4), ("order_status_history", 13), ("order_drafts", 1)),
        "payments.db": (("payments", 4), ("withdrawals", 1), ("balance_transactions", 5)),
        "reviews.db": (("reviews", 2), ("executor_ratings", 1)),
        "support.db": (("tickets", 3), ("ticket_messages", 3)),
        "notifications.db": (("notifications", 5),),
        "audit.db": (("audit_log", 7),),
    }
    for db_name, checks in expected.items():
        with sqlite3.connect(DATA_DIR / db_name) as conn:
            for table, count in checks:
                actual = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if actual != count:
                    raise SystemExit(f"{db_name}.{table}: ожидалось {count}, получено {actual}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="удалить базы и создать заново")
    args = parser.parse_args()

    if args.reset:
        recreate_databases()
    seed_identity()
    seed_catalog()
    seed_orders()
    seed_payments()
    seed_reviews()
    seed_support()
    seed_platform()
    verify()
    print("Демонстрационные данные PetCare загружены.")
    print("Учётные записи: anna@petcare.ru, marat@petcare.ru, dina@petcare.ru, ildar@petcare.ru")
    print(f"Пароль для всех: {PASSWORD}")


if __name__ == "__main__":
    main()
