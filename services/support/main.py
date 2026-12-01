"""Точка входа микросервиса К6 «Поддержка и споры»."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from services.support.database import init_db
from services.support.routes import router
from shared.config import SERVICE_PORTS
from shared.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PetCare · К6 Поддержка и споры",
    description="Обращения, вложения, переписка и решения. Схема support базы PostgreSQL.",
    version="1.0.0",
    lifespan=lifespan,
)
install_error_handlers(app)
app.include_router(router)


if __name__ == "__main__":
    uvicorn.run(
        "services.support.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["support"],
        reload=True,
    )
