"""Точка входа микросервиса К1 «Пользователи и верификация»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.identity.database import init_db
from services.identity.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К1 Пользователи и верификация",
    description=(
        "Учётные записи, питомцы, заявки на верификацию и меры модерации. "
        "Схема identity базы PostgreSQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.identity.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["identity"],
        reload=True,
    )
