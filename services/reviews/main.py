"""Точка входа микросервиса К5 «Отзывы и рейтинг»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.reviews.database import init_db
from services.reviews.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К5 Отзывы и рейтинг",
    description="Отзывы по заказам и агрегированный рейтинг. Схема reviews базы PostgreSQL.",
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.reviews.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["reviews"],
        reload=True,
    )
