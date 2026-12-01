"""Межсервисные HTTP-вызовы и вспомогательные события платформы."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from shared.config import SERVICE_URLS

logger = logging.getLogger("petcare.clients")

DEFAULT_TIMEOUT = 6.0


class ServiceCallError(Exception):
    """Ошибка вызова другого микросервиса."""

    def __init__(self, service: str, status_code: int, detail: Any) -> None:
        self.service = service
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{service}: HTTP {status_code}: {detail}")


async def call(
    service: str,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Any:
    """Выполняет запрос к сервису и возвращает JSON-ответ."""
    base_url = SERVICE_URLS[service]
    async with httpx.AsyncClient(base_url=base_url, timeout=timeout) as client:
        response = await client.request(
            method, path, params=params, json=json, files=files, headers=headers
        )

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise ServiceCallError(service, response.status_code, detail)

    if not response.content:
        return None
    return response.json()


async def try_call(
    service: str,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any | None:
    """Вызов, сбой которого не должен прерывать основной сценарий."""
    try:
        return await call(
            service, method, path, params=params, json=json, headers=headers, timeout=2.5
        )
    except Exception as exc:  # noqa: BLE001 - платформенное событие не критично
        logger.warning("Сервис %s недоступен: %s", service, exc)
        return None


async def notify(user_id: int, topic: str, payload: str) -> None:
    """Создаёт уведомление через сквозной сервис."""
    await try_call(
        "notifications",
        "POST",
        "/notifications",
        json={"user_id": user_id, "topic": topic, "payload": payload},
    )


async def audit(
    actor_id: int | None,
    object_type: str,
    object_id: int | None,
    description: str,
) -> None:
    """Пишет событие в журнал действий."""
    await try_call(
        "audit",
        "POST",
        "/audit",
        json={
            "actor_id": actor_id,
            "object_type": object_type,
            "object_id": object_id,
            "description": description,
        },
    )
