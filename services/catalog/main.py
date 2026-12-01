"""Точка входа микросервиса К2 «Каталог услуг»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.catalog.database import init_db
from services.catalog.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К2 Каталог услуг",
    description=(
        "Категории, справочник услуг и предложения исполнителей. Схема catalog базы PostgreSQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.catalog.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["catalog"],
        reload=True,
    )
