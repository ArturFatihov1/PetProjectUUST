"""Точка входа микросервиса К3 «Заказы»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.orders.database import init_db
from services.orders.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К3 Заказы",
    description=(
        "Оформление, статусы и выполнение заказов. Схема orders базы PostgreSQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.orders.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["orders"],
        reload=True,
    )
