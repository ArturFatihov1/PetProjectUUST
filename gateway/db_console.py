"""Встроенная SQL-консоль PostgreSQL для проверки данных PetCare.

Консоль доступна по адресу /db и работает через API шлюза. Запросы
выполняются в транзакции только для чтения с ограничением времени, поэтому
страница пригодна для демонстрации подключения базы данных, но не заменяет
административный клиент СУБД.
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime, time as datetime_time
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from shared.config import (
    DATABASE_URL,
    DB_BACKEND,
    DB_MAX_OVERFLOW,
    DB_POOL_RECYCLE,
    DB_POOL_SIZE,
    DB_POOL_TIMEOUT,
    DB_SCHEMAS,
    PG_DATABASE,
    PG_HOST,
    PG_PORT,
    PG_USER,
)

router = APIRouter(prefix="/api/db", tags=["database"])

console_engine = create_engine(
    DATABASE_URL,
    pool_size=2,
    max_overflow=2,
    pool_pre_ping=True,
    connect_args={
        "options": "-cdefault_transaction_read_only=on -cstatement_timeout=5000"
    },
)

TYPE_NAMES = {
    16: "bool",
    20: "int8",
    21: "int2",
    23: "int4",
    25: "text",
    114: "json",
    700: "float4",
    701: "float8",
    1042: "char",
    1043: "varchar",
    1082: "date",
    1083: "time",
    1114: "timestamp",
    1184: "timestamptz",
    1700: "numeric",
    2950: "uuid",
    3802: "jsonb",
}

ALLOWED_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=8000)
    schema_name: str = "orders"
    limit: int = Field(default=200, ge=1, le=500)


def _check_query(query: str) -> str:
    stripped = query.strip().rstrip(";").strip()
    if not stripped:
        raise HTTPException(status_code=400, detail="Пустой запрос.")
    if not ALLOWED_START.match(stripped):
        raise HTTPException(
            status_code=400,
            detail="Разрешены только запросы SELECT и WITH.",
        )
    if ";" in stripped:
        raise HTTPException(
            status_code=400,
            detail="За один раз выполняется один запрос.",
        )
    return stripped


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, datetime_time)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "<двоичные данные>"
    return value


def _describe(cursor) -> list[dict[str, str]]:
    columns: list[dict[str, str]] = []
    for item in cursor.description or []:
        columns.append(
            {
                "name": item[0],
                "type": TYPE_NAMES.get(item[1], "text"),
            }
        )
    return columns


def _connect_query(schema: str):
    if schema not in DB_SCHEMAS:
        raise HTTPException(status_code=400, detail="Неизвестная схема.")
    return console_engine.connect()


@router.get("/meta", summary="Параметры подключения и состав базы")
def meta() -> dict[str, Any]:
    try:
        with console_engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT version(), current_database(), current_user, "
                    "host(inet_server_addr()), inet_server_port(), "
                    "current_setting('server_encoding'), "
                    "pg_size_pretty(pg_database_size(current_database()))"
                )
            ).one()
            columns_by_table = {
                (schema, table): count
                for schema, table, count in connection.execute(
                    text(
                        "SELECT table_schema, table_name, COUNT(*) "
                        "FROM information_schema.columns "
                        "WHERE table_schema = ANY(:schemas) "
                        "GROUP BY table_schema, table_name"
                    ),
                    {"schemas": list(DB_SCHEMAS)},
                )
            }

            schemas: list[dict[str, Any]] = []
            total_tables = 0
            total_rows = 0
            for schema in DB_SCHEMAS:
                tables = connection.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = :schema AND table_type = 'BASE TABLE' "
                        "ORDER BY table_name"
                    ),
                    {"schema": schema},
                ).scalars().all()
                items = []
                schema_rows = 0
                for table in tables:
                    count = connection.execute(
                        text(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
                    ).scalar_one()
                    schema_rows += count
                    items.append(
                        {
                            "name": table,
                            "rows": count,
                            "columns": columns_by_table.get((schema, table), 0),
                        }
                    )
                schemas.append(
                    {"name": schema, "tables": items, "rows": schema_rows}
                )
                total_tables += len(items)
                total_rows += schema_rows
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Нет подключения к PostgreSQL: {exc.__class__.__name__}",
        ) from exc

    version = row[0]
    short_version = " ".join(version.split()[:2]).rstrip(",")
    return {
        "status": "online",
        "backend": DB_BACKEND,
        "driver": "psycopg 3",
        "server": {
            "version": short_version,
            "version_full": version,
            "database": row[1],
            "user": row[2],
            "host": row[3] or PG_HOST,
            "port": row[4] or PG_PORT,
            "encoding": row[5],
            "size": row[6],
        },
        "connection": {
            "host": PG_HOST,
            "port": PG_PORT,
            "database": PG_DATABASE,
            "user": PG_USER,
            "url": f"postgresql://{PG_USER}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}",
        },
        "pool": {
            "size": DB_POOL_SIZE,
            "max_overflow": DB_MAX_OVERFLOW,
            "timeout": DB_POOL_TIMEOUT,
            "recycle": DB_POOL_RECYCLE,
            "pre_ping": True,
        },
        "schemas": schemas,
        "totals": {
            "schemas": len(schemas),
            "tables": total_tables,
            "rows": total_rows,
        },
    }


@router.post("/query", summary="Выполнить SELECT-запрос")
def run_query(body: QueryRequest) -> dict[str, Any]:
    query = _check_query(body.sql)
    started = time.perf_counter()
    try:
        with _connect_query(body.schema_name) as connection:
            connection.execute(
                text(f'SET search_path TO "{body.schema_name}", public')
            )
            result = connection.execute(text(query))
            columns = _describe(result.cursor)
            rows = result.fetchmany(body.limit + 1)
            truncated = len(rows) > body.limit
            rows = rows[: body.limit]
    except SQLAlchemyError as exc:
        message = str(getattr(exc, "orig", exc))
        raise HTTPException(status_code=400, detail=message) from exc

    duration = round((time.perf_counter() - started) * 1000, 1)
    return {
        "columns": columns,
        "rows": [[_json_value(value) for value in row] for row in rows],
        "row_count": len(rows),
        "truncated": truncated,
        "duration_ms": duration,
        "schema": body.schema_name,
        "read_only": True,
    }


@router.post("/explain", summary="План выполнения запроса")
def explain(body: QueryRequest) -> dict[str, Any]:
    query = _check_query(body.sql)
    try:
        with _connect_query(body.schema_name) as connection:
            connection.execute(
                text(f'SET search_path TO "{body.schema_name}", public')
            )
            rows = connection.execute(
                text("EXPLAIN (FORMAT TEXT) " + query)
            ).scalars().all()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"plan": list(rows)}
