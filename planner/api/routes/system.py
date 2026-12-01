"""Системные маршруты: сведения о приложении и проверка состояния."""

import logging

from fastapi import APIRouter

from api.dependencies import DatabaseDep
from core.config import get_settings
from schemas.common import AppInfo, Health

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])


@router.get("/", response_model=AppInfo, summary="Сведения о приложении")
async def app_info() -> AppInfo:
    """Возвращает имя, версию и ссылки на документацию."""
    settings = get_settings()
    return AppInfo(
        name=settings.app_name,
        version=settings.app_version,
        description=settings.app_description,
        docs="/docs",
        redoc="/redoc",
    )


@router.get("/health", response_model=Health, summary="Проверка состояния")
async def health(database: DatabaseDep) -> Health:
    """Проверяет приложение и доступность MongoDB."""
    settings = get_settings()
    try:
        await database.ping()
        mongodb = "ok"
        status_value = "ok"
    except Exception:
        logger.exception("Проверка MongoDB завершилась ошибкой")
        mongodb = "unavailable"
        status_value = "degraded"
    return Health(
        status=status_value,
        app=settings.app_name,
        version=settings.app_version,
        database=database.name,
        mongodb=mongodb,
    )
