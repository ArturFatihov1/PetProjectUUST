"""Точка входа микросервиса К4 «Платежи и выплаты»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.payments.database import init_db
from services.payments.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К4 Платежи и выплаты",
    description=(
        "Платежи, возвраты, баланс и вывод средств. Схема payments базы PostgreSQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.payments.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["payments"],
        reload=True,
    )
