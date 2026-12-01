"""Зависимости FastAPI: репозитории, сервисы и подключение к базе."""

from typing import Annotated

from fastapi import Depends

from database.connection import Database, db
from database.repositories.events import EventRepository
from database.repositories.users import UserRepository
from services.events import EventService
from services.users import UserService


def get_database() -> Database:
    """Возвращает объект подключения к MongoDB."""
    return db


def get_event_repository() -> EventRepository:
    """Создаёт репозиторий событий."""
    return EventRepository()


def get_user_repository() -> UserRepository:
    """Создаёт репозиторий пользователей."""
    return UserRepository()


def get_event_service(
    repository: Annotated[EventRepository, Depends(get_event_repository)],
) -> EventService:
    """Собирает сервис событий с репозиторием."""
    return EventService(repository)


def get_user_service(
    repository: Annotated[UserRepository, Depends(get_user_repository)],
) -> UserService:
    """Собирает сервис пользователей с репозиторием."""
    return UserService(repository)


DatabaseDep = Annotated[Database, Depends(get_database)]
EventServiceDep = Annotated[EventService, Depends(get_event_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
