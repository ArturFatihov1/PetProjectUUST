"""Обработчики ошибок: HTML для интерфейса и JSON для API."""

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.templates import templates

ERROR_TITLES = {
    400: "Некорректный запрос",
    401: "Требуется вход",
    403: "Доступ запрещён",
    404: "Страница не найдена",
    405: "Метод не поддерживается",
    409: "Конфликт данных",
    422: "Некорректные данные",
    500: "Внутренняя ошибка",
}


def _is_ui(request: Request) -> bool:
    """Определяет, запрошена ли страница интерфейса."""
    return request.url.path.startswith("/ui")


def _render_error(request: Request, status_code: int, detail: str):
    """Возвращает HTML-страницу ошибки."""
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "status_code": status_code,
            "title": ERROR_TITLES.get(status_code, "Ошибка"),
            "detail": detail,
        },
        status_code=status_code,
    )


def register_web_error_handlers(app: FastAPI) -> None:
    """Регистрирует обработчики, которые учитывают тип клиента."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ):
        if _is_ui(request):
            return _render_error(request, exc.status_code, str(exc.detail))
        return JSONResponse(
            {"detail": exc.detail},
            status_code=exc.status_code,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ):
        if _is_ui(request):
            return _render_error(
                request,
                422,
                "Проверьте параметры страницы и повторите попытку.",
            )
        return await request_validation_exception_handler(request, exc)
