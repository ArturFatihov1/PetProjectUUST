"""Создание отдельного подключения SQLite для каждого микросервиса."""

from __future__ import annotations

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from shared.config import DATA_DIR


def create_db_engine(db_name: str) -> Engine:
    """Создаёт движок SQLite для базы конкретного сервиса."""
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
