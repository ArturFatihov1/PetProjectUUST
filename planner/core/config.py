"""Конфигурация приложения, читаемая из переменных окружения и файла .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Настройки приложения с значениями по умолчанию для локального запуска."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Planner"
    app_description: str = (
        "Планировщик событий: ПЗ №10 «Создание интерфейса пользователя (UI) "
        "на основе шаблонизатора Jinja»"
    )
    app_version: str = "5.0.0"
    debug: bool = False
    log_level: str = "INFO"

    host: str = "0.0.0.0"
    port: int = 8080

    database_url: str = "mongodb://127.0.0.1:27017/planner"
    database_name: str = "planner"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Возвращает единственный экземпляр настроек приложения."""
    return Settings()
