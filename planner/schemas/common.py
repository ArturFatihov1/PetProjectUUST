"""Общие схемы ответов: сообщения, состояние приложения и ошибки."""

from pydantic import BaseModel, ConfigDict


class Message(BaseModel):
    """Короткий ответ с текстовым сообщением."""

    message: str


class Health(BaseModel):
    """Состояние приложения и подключения к MongoDB."""

    status: str
    app: str
    version: str
    database: str
    mongodb: str


class AppInfo(BaseModel):
    """Сведения о приложении и доступной документации."""

    name: str
    version: str
    description: str
    docs: str
    redoc: str


class ErrorResponse(BaseModel):
    """Схема ошибки, возвращаемой прикладными исключениями."""

    detail: str

    model_config = ConfigDict(
        json_schema_extra={"example": {"detail": "Event with supplied ID does not exist"}}
    )
