"""
Конфигурация приложения. Читается из переменных окружения и .env.

Все настройки в одном месте; никаких os.getenv'ов вне этого файла.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Настройки приложения. Любое поле можно переопределить через env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Окружение ---
    app_env: Literal["development", "production"] = "development"
    app_debug: bool = True
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # --- Безопасность ---
    app_secret_key: SecretStr = Field(default=SecretStr("dev-secret-change-me"))
    app_jwt_algorithm: str = "HS256"
    app_access_token_ttl_min: int = 15
    app_refresh_token_ttl_days: int = 30
    app_encryption_key: SecretStr = Field(default=SecretStr("dev-fernet-change-me"))

    # --- CORS ---
    app_cors_origins: str = "http://localhost:47821,http://127.0.0.1:47821"

    # --- БД ---
    database_url: str = "postgresql+asyncpg://crypto:crypto@127.0.0.1:5432/crypto_bot"
    database_pool_size: int = 10
    database_max_overflow: int = 5
    database_pool_recycle_sec: int = 1800
    database_echo: bool = False

    # --- Redis ---
    redis_url: str = "redis://127.0.0.1:6379/0"

    # --- Связь с ботом ---
    bot_project_root: str = "/home/crypto_bot"
    bot_service_name: str = "crypto-bot"
    bot_config_yaml: str = "/home/crypto_bot/config.yaml"

    # --- Telegram OAuth (опционально) ---
    telegram_login_bot_token: SecretStr | None = None
    telegram_login_bot_id: str | None = None

    # --- Лимиты ---
    app_rate_limit_login: str = "5/5min"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.app_cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Кэшированный singleton настроек. Использовать как Depends в роутерах."""
    return AppSettings()
