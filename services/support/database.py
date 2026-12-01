"""Подключение сервиса К6 к схеме support базы PostgreSQL."""

from sqlmodel import SQLModel

from services.support import models  # noqa: F401 - регистрирует таблицы в metadata
from shared.database import create_db_engine, session_factory

engine = create_db_engine("support")
get_session = session_factory(engine)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
