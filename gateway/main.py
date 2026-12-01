"""Точка входа API-шлюза и статического интерфейса PetCare."""

from __future__ import annotations

from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gateway.db_console import router as db_router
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
app.include_router(db_router)


@app.get("/db", include_in_schema=False)
def db_console_page() -> FileResponse:
    """Встроенная SQL-консоль PostgreSQL."""
    return FileResponse(FRONTEND_DIR / "db.html")


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    uvicorn.run(
        "gateway.main:app",
        host="127.0.0.1",
        port=SERVICE_PORTS["gateway"],
        reload=True,
    )
