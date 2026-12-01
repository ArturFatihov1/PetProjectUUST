r"""Перенос демонстрационных данных из SQLite в PostgreSQL.

Порядок работы:
    .\.venv\Scripts\python.exe scripts\seed_demo.py --reset
    .\.venv\Scripts\python.exe scripts\migrate_to_postgres.py --reset

Скрипт создаёт по схеме на каждый сервис, переносит строки с сохранением
идентификаторов и восстанавливает последовательности SERIAL, чтобы новые
записи API не конфликтовали с перенесёнными.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["PETCARE_DB_BACKEND"] = "postgres"

from shared.config import (  # noqa: E402
    DATA_DIR,
    DB_SCHEMAS,
    PG_DATABASE,
    PG_HOST,
    PG_PASSWORD,
    PG_PORT,
    PG_USER,
)

REPORT_FILE = DATA_DIR / "postgres_migration.json"


def connect(schema: str | None = None) -> psycopg.Connection:
    options = f"-csearch_path={schema},public" if schema else None
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_USER,
        password=PG_PASSWORD,
        options=options,
    )


def drop_schemas() -> None:
    with connect() as connection:
        connection.autocommit = True
        with connection.cursor() as cursor:
            for schema in DB_SCHEMAS:
                cursor.execute(
                    sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(
                        sql.Identifier(schema)
                    )
                )
                print(f"Схема {schema:14} удалена")


def create_tables() -> None:
    """Создаёт таблицы в отдельном процессе на каждый сервис.

    SQLModel хранит все модели в общем metadata, поэтому импорт восьми
    сервисов в одном процессе создал бы все 23 таблицы в каждой схеме.
    """
    environment = os.environ.copy()
    environment["PETCARE_DB_BACKEND"] = "postgres"
    for schema in DB_SCHEMAS:
        code = f"from services.{schema}.database import init_db; init_db()"
        subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=environment,
            check=True,
        )


def sqlite_tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY rowid"
    ).fetchall()
    return [row[0] for row in rows]


def boolean_columns(cursor: psycopg.Cursor, schema: str, table: str) -> set[str]:
    cursor.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s AND data_type = 'boolean'",
        (schema, table),
    )
    return {row[0] for row in cursor.fetchall()}


def truncate_schema(cursor: psycopg.Cursor, schema: str, tables: list[str]) -> None:
    if not tables:
        return
    identifiers = [
        sql.SQL("{}.{}").format(sql.Identifier(schema), sql.Identifier(table))
        for table in tables
    ]
    cursor.execute(
        sql.SQL("TRUNCATE TABLE {} RESTART IDENTITY CASCADE").format(
            sql.SQL(", ").join(identifiers)
        )
    )


def reset_sequence(
    cursor: psycopg.Cursor, schema: str, table: str, columns: list[str]
) -> None:
    if "id" not in columns:
        return
    relation = f'"{schema}"."{table}"'
    cursor.execute(
        sql.SQL("SELECT COALESCE(MAX(id), 0) FROM {}.{}").format(
            sql.Identifier(schema), sql.Identifier(table)
        )
    )
    maximum = cursor.fetchone()[0]
    cursor.execute(
        "SELECT setval(pg_get_serial_sequence(%s, 'id'), %s, %s)",
        (relation, maximum if maximum else 1, bool(maximum)),
    )


def copy_schema(schema: str) -> dict[str, int]:
    db_path = DATA_DIR / f"{schema}.db"
    if not db_path.exists():
        raise SystemExit(
            f"Не найдена база {db_path}. Сначала выполните: "
            "python scripts/seed_demo.py --reset"
        )

    source = sqlite3.connect(db_path)
    tables = sqlite_tables(source)
    counts: dict[str, int] = {}

    with connect(schema) as connection:
        with connection.cursor() as cursor:
            truncate_schema(cursor, schema, tables)

        for table in tables:
            columns = [
                row[1] for row in source.execute(f'PRAGMA table_info("{table}")')
            ]
            rows = source.execute(f'SELECT * FROM "{table}"').fetchall()
            with connection.cursor() as meta_cursor:
                bools = boolean_columns(meta_cursor, schema, table)
            if bools:
                indexes = [index for index, name in enumerate(columns) if name in bools]
                prepared = []
                for row in rows:
                    values = list(row)
                    for index in indexes:
                        if values[index] is not None:
                            values[index] = bool(values[index])
                    prepared.append(tuple(values))
                rows = prepared

            if rows:
                statement = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                    sql.Identifier(schema),
                    sql.Identifier(table),
                    sql.SQL(", ").join(sql.Identifier(name) for name in columns),
                    sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
                )
                with connection.cursor() as cursor:
                    cursor.executemany(statement, rows)
            counts[table] = len(rows)

        with connection.cursor() as cursor:
            for table in tables:
                columns = [
                    row[1] for row in source.execute(f'PRAGMA table_info("{table}")')
                ]
                reset_sequence(cursor, schema, table, columns)
                cursor.execute(
                    sql.SQL("ANALYZE {}.{}").format(
                        sql.Identifier(schema), sql.Identifier(table)
                    )
                )
        connection.commit()

    source.close()
    return counts


def verify(schema: str, expected: dict[str, int]) -> None:
    with connect(schema) as connection, connection.cursor() as cursor:
        for table, count in expected.items():
            cursor.execute(
                sql.SQL("SELECT COUNT(*) FROM {}.{}").format(
                    sql.Identifier(schema), sql.Identifier(table)
                )
            )
            actual = cursor.fetchone()[0]
            if actual != count:
                raise SystemExit(
                    f"{schema}.{table}: ожидалось {count}, получено {actual}"
                )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="удалить схемы и создать заново")
    args = parser.parse_args()

    if args.reset:
        drop_schemas()
    create_tables()

    summary: dict[str, dict[str, int]] = {}
    for schema in DB_SCHEMAS:
        counts = copy_schema(schema)
        verify(schema, counts)
        summary[schema] = counts
        total = sum(counts.values())
        print(f"Схема {schema:14} таблиц: {len(counts):2}  строк: {total:3}")

    REPORT_FILE.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tables = sum(len(counts) for counts in summary.values())
    rows = sum(sum(counts.values()) for counts in summary.values())
    print(f"Перенесено схем: {len(summary)}, таблиц: {tables}, строк: {rows}")
    print(f"Сводка: {REPORT_FILE}")


if __name__ == "__main__":
    main()
