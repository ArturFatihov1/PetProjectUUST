"""Подключение сервиса К5 к схеме reviews базы PostgreSQL."""

from sqlmodel import SQLModel

from services.reviews import models  # noqa: F401 - регистрирует таблицы в metadata
from shared.database import create_db_engine, session_factory

engine = create_db_engine("reviews")
get_session = session_factory(engine)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
