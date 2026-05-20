"""
Безопасность: argon2 для паролей, JWT для токенов, Fernet для шифрования секретов.

Здесь только криптография — никаких обращений к БД или Redis.
Сервисы домена auth поверх этого собирают login/refresh/2FA логику.
"""

from __future__ import annotations

import datetime as dt
import secrets
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.settings_app import get_settings

# Один экземпляр на процесс (потокобезопасный).
_password_hasher = PasswordHasher()


# ──────────────────────── Пароли ────────────────────────

def hash_password(plain: str) -> str:
    """Argon2-хэш пароля."""
    return _password_hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Проверка пароля. Возвращает True/False, не бросает."""
    try:
        return _password_hasher.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    except Exception:
        # повреждённый хэш и т.п.
        return False


def password_needs_rehash(hashed: str) -> bool:
    """Если параметры argon2 устарели — стоит перехэшировать пароль."""
    return _password_hasher.check_needs_rehash(hashed)


# ──────────────────────── JWT ────────────────────────

def encode_jwt(payload: dict[str, Any]) -> str:
    """Подписать JWT текущим секретом."""
    settings = get_settings()
    return jwt.encode(
        payload,
        settings.app_secret_key.get_secret_value(),
        algorithm=settings.app_jwt_algorithm,
    )


def decode_jwt(token: str) -> dict[str, Any]:
    """Декодировать JWT. Бросает jwt.PyJWTError при невалидном токене."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.app_secret_key.get_secret_value(),
        algorithms=[settings.app_jwt_algorithm],
    )


def make_jti() -> str:
    """ID токена (для refresh-rotation, чтобы можно было отозвать)."""
    return secrets.token_urlsafe(24)


def access_token_expires_at() -> dt.datetime:
    settings = get_settings()
    return dt.datetime.now(tz=dt.UTC) + dt.timedelta(minutes=settings.app_access_token_ttl_min)


def refresh_token_expires_at() -> dt.datetime:
    settings = get_settings()
    return dt.datetime.now(tz=dt.UTC) + dt.timedelta(days=settings.app_refresh_token_ttl_days)


# ──────────────────────── Шифрование секретов ────────────────────────

def _get_fernet() -> Fernet:
    """Подгружаем Fernet с ключом из настроек. Ключ = base64-32 байта."""
    key = get_settings().app_encryption_key.get_secret_value()
    if not isinstance(key, str):
        raise RuntimeError("APP_ENCRYPTION_KEY должен быть строкой")
    return Fernet(key.encode())


def encrypt_secret(plain: str) -> str:
    """Шифрование секрета (для хранения в БД)."""
    return _get_fernet().encrypt(plain.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    """Расшифровка. Бросает InvalidToken если ключ неверный или данные битые."""
    return _get_fernet().decrypt(encrypted.encode()).decode()


def safe_decrypt_secret(encrypted: str | None) -> str | None:
    """Тихая версия: вернёт None, если расшифровать не удалось."""
    if not encrypted:
        return None
    try:
        return decrypt_secret(encrypted)
    except InvalidToken:
        return None


def mask_secret(value: str | None, visible_tail: int = 4) -> str:
    """Маска секрета для отображения: `sk-***...***74a3`."""
    if not value:
        return ""
    if len(value) <= visible_tail + 3:
        return "***"
    return f"{value[:3]}***...***{value[-visible_tail:]}"
