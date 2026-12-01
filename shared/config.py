"""Общие настройки микросервисов PetCare."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("PETCARE_DATA_DIR", ROOT_DIR / "data"))
UPLOAD_DIR = Path(os.getenv("PETCARE_UPLOAD_DIR", DATA_DIR / "uploads"))

SERVICE_PORTS = {
    "identity": 8001,
    "catalog": 8002,
    "orders": 8003,
    "payments": 8004,
    "reviews": 8005,
    "support": 8006,
    "notifications": 8007,
    "audit": 8008,
    "gateway": 8080,
}

SERVICE_URLS = {
    name: os.getenv(f"PETCARE_{name.upper()}_URL", f"http://127.0.0.1:{port}")
    for name, port in SERVICE_PORTS.items()
}

# --- Подключение к базе данных ------------------------------------------------
#
# По умолчанию проект работает с PostgreSQL. Для автономной проверки без
# сервера можно вернуться к SQLite: PETCARE_DB_BACKEND=sqlite.
DB_BACKEND = os.getenv("PETCARE_DB_BACKEND", "postgres").strip().lower()

PG_HOST = os.getenv("PETCARE_PG_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("PETCARE_PG_PORT", "5433"))
PG_DATABASE = os.getenv("PETCARE_PG_DATABASE", "petcare")
PG_USER = os.getenv("PETCARE_PG_USER", "postgres")
PG_PASSWORD = os.getenv("PETCARE_PG_PASSWORD", "petcare")

DB_POOL_SIZE = int(os.getenv("PETCARE_DB_POOL_SIZE", "5"))
DB_MAX_OVERFLOW = int(os.getenv("PETCARE_DB_MAX_OVERFLOW", "10"))
DB_POOL_TIMEOUT = int(os.getenv("PETCARE_DB_POOL_TIMEOUT", "30"))
DB_POOL_RECYCLE = int(os.getenv("PETCARE_DB_POOL_RECYCLE", "1800"))

DATABASE_URL = os.getenv(
    "PETCARE_DATABASE_URL",
    "postgresql+psycopg://{user}:{password}@{host}:{port}/{database}".format(
        user=quote_plus(PG_USER),
        password=quote_plus(PG_PASSWORD),
        host=PG_HOST,
        port=PG_PORT,
        database=PG_DATABASE,
    ),
)

# Имя схемы PostgreSQL совпадает с именем сервиса. Схемы перечислены в порядке
# загрузки: сначала справочники и пользователи, затем зависимые контексты.
DB_SCHEMAS = (
    "identity",
    "catalog",
    "orders",
    "payments",
    "reviews",
    "support",
    "notifications",
    "audit",
)

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
