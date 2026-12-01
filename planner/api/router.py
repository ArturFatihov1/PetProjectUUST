"""Сборка всех маршрутов приложения."""

from fastapi import APIRouter

from api.routes.events import router as events_router
from api.routes.pages import router as pages_router
from api.routes.system import router as system_router
from api.routes.users import router as users_router

api_router = APIRouter()
api_router.include_router(system_router)
api_router.include_router(events_router)
api_router.include_router(users_router)
api_router.include_router(pages_router)
