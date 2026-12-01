"""Подключение сервиса К3 к схеме orders базы PostgreSQL."""

from sqlmodel import SQLModel

from services.orders import models  # noqa: F401 - регистрирует таблицы в metadata
from shared.database import create_db_engine, session_factory

engine = create_db_engine("orders")
get_session = session_factory(engine)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
