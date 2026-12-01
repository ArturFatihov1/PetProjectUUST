"""Точка входа API-шлюза и статического интерфейса PetCare."""

from __future__ import annotations

from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from gateway.routes import router
from shared.config import ROOT_DIR, SERVICE_PORTS
from shared.errors import install_error_handlers

FRONTEND_DIR = ROOT_DIR / "frontend"

app = FastAPI(
    title="PetCare · API-шлюз",
    description=(
        "Единая точка входа для интерфейса: каталог, заказы, оплата, отзывы, "
        "поддержка и административные операции."
    ),
    version="1.0.0",
)
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    uvicorn.run(
        "gateway.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["gateway"],
        reload=True,
    )
