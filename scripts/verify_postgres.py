"""Проверка подключения PostgreSQL через API шлюза и SQL-консоль."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "figures" / "postgres_check.json"
BASE = "http://127.0.0.1:8080"

ORDERS_JOIN = """
SELECT
    o.number          AS "Заказ",
    u.full_name       AS "Владелец",
    o.status          AS "Статус",
    o.scheduled_date  AS "Дата",
    o.total           AS "Сумма, ₽",
    COUNT(h.id)       AS "Событий"
FROM orders.orders AS o
JOIN identity.users AS u ON u.id = o.owner_id
LEFT JOIN orders.order_status_history AS h ON h.order_id = o.id
GROUP BY o.id, u.full_name
ORDER BY o.number
""".strip()

SCHEMA_SUMMARY = """
SELECT
    t.table_schema AS "Схема",
    COUNT(*)       AS "Таблиц"
FROM information_schema.tables AS t
WHERE t.table_schema IN (
    'identity', 'catalog', 'orders', 'payments',
    'reviews', 'support', 'notifications', 'audit'
)
GROUP BY t.table_schema
ORDER BY t.table_schema
""".strip()


def main() -> None:
    health = requests.get(f"{BASE}/api/health", timeout=20)
    health.raise_for_status()
    services = health.json()["services"]
    down = [item["name"] for item in services if item["status"] != "ok"]
    if down:
        raise SystemExit(f"Сервисы недоступны: {', '.join(down)}")

    meta_response = requests.get(f"{BASE}/api/db/meta", timeout=20)
    meta_response.raise_for_status()
    meta = meta_response.json()

    checks = []
    for name, query in (("orders_join", ORDERS_JOIN), ("schema_summary", SCHEMA_SUMMARY)):
        response = requests.post(
            f"{BASE}/api/db/query",
            json={"sql": query, "schema_name": "orders", "limit": 200},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        checks.append({"name": name, "query": query, **data})
        print(f"{name}: {data['row_count']} строк, {data['duration_ms']} мс")

    result = {
        "health": health.json(),
        "meta": meta,
        "checks": checks,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"PostgreSQL {meta['server']['version']}: "
        f"{meta['totals']['schemas']} схем, "
        f"{meta['totals']['tables']} таблиц, "
        f"{meta['totals']['rows']} строк"
    )
    print(f"Результат: {OUT}")


if __name__ == "__main__":
    sys.exit(main())
