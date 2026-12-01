"""Единые обработчики ошибок межсервисного взаимодействия."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from shared.clients import ServiceCallError


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceCallError)
    async def service_error_handler(_request: Request, exc: ServiceCallError):
        status_code = exc.status_code if 400 <= exc.status_code < 500 else 502
        return JSONResponse(
            status_code=status_code,
            content={
                "detail": exc.detail,
                "service": exc.service,
            },
        )
