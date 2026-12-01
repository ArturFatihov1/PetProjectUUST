"""Точка входа приложения Planner."""

from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.errors import register_web_error_handlers
from api.middleware import RequestLoggingMiddleware
from api.router import api_router
from core.config import Settings, get_settings
from core.exceptions import register_exception_handlers
from core.logging import configure_logging
from database.connection import close_database, init_database

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

OPENAPI_TAGS = [
    {
        "name": "system",
        "description": "Сведения о приложении и проверка состояния MongoDB.",
    },
    {
        "name": "events",
        "description": "Создание, чтение, обновление и удаление событий.",
    },
    {
        "name": "users",
        "description": "Регистрация пользователя и проверка учётных данных.",
    },
]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Собирает приложение из компонентов: конфигурации, БД, API и шаблонов."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        configure_logging(settings.log_level)
        await init_database(settings)
        yield
        await close_database()

    application = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        lifespan=lifespan,
        openapi_tags=OPENAPI_TAGS,
    )
    application.mount(
        "/static",
        StaticFiles(directory=STATIC_DIR),
        name="static",
    )
    application.add_middleware(RequestLoggingMiddleware)
    register_exception_handlers(application)
    register_web_error_handlers(application)
    application.include_router(api_router)
    return application


app = create_app()
settings = get_settings()


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
