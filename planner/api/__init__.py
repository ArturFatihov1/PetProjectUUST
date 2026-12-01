"""Пакет API: зависимости, middleware и маршруты."""

from api.dependencies import (
    DatabaseDep,
    EventServiceDep,
    UserServiceDep,
    get_database,
    get_event_service,
    get_user_service,
)
from api.router import api_router

__all__ = [
    "DatabaseDep",
    "EventServiceDep",
    "UserServiceDep",
    "get_database",
    "get_event_service",
    "get_user_service",
    "api_router",
]
