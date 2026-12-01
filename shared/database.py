"""Создание подключения к базе данных для каждого микросервиса.

Основной режим — PostgreSQL: одна база petcare, отдельная схема на сервис.
Схема выбирается через параметр search_path, поэтому модели SQLModel остаются
без квалифицированных имён таблиц. Режим SQLite сохранён для автономного
запуска без сервера баз данных.
"""

from __future__ import annotations

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from shared.config import (
    DATA_DIR,
    DATABASE_URL,
    DB_BACKEND,
    DB_MAX_OVERFLOW,
    DB_POOL_RECYCLE,
    DB_POOL_SIZE,
    DB_POOL_TIMEOUT,
)


def is_postgres() -> bool:
    """Возвращает True, если выбрано подключение к PostgreSQL."""
    return DB_BACKEND == "postgres"


def create_db_engine(db_name: str) -> Engine:
    """Создаёт движок для базы конкретного сервиса.

    В режиме PostgreSQL каждому сервису соответствует схема с именем сервиса.
    Схема создаётся при первом подключении, до создания таблиц.
    """
    if is_postgres():
        engine = create_engine(
            DATABASE_URL,
            echo=False,
            pool_size=DB_POOL_SIZE,
            max_overflow=DB_MAX_OVERFLOW,
            pool_timeout=DB_POOL_TIMEOUT,
            pool_recycle=DB_POOL_RECYCLE,
            pool_pre_ping=True,
            connect_args={
                "options": f"-csearch_path={db_name},public",
                "connect_timeout": 5,
            },
        )
        with engine.begin() as connection:
            connection.execute(
                text(f'CREATE SCHEMA IF NOT EXISTS "{db_name}"')
            )
        return engine

    db_path = DATA_DIR / f"{db_name}.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False, "timeout": 5},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def create_all(engine: Engine) -> None:
    """Создаёт таблицы, объявленные в моделях текущего процесса."""
    SQLModel.metadata.create_all(engine)


def session_factory(engine: Engine):
    """Возвращает зависимость FastAPI с сессией SQLModel."""

    def get_session():
        with Session(engine) as session:
            yield session

    return get_session
