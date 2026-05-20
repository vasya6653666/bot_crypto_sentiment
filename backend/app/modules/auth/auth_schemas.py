"""
Pydantic-схемы домена auth.

Используются и в роутере (валидация входа/выхода), и для возврата фронту.
camelCase в JSON наследуется из SharedBaseSchema.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import EmailStr, Field

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import UserRole


# ───────────── Запросы ─────────────

class LoginRequest(SharedBaseSchema):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, min_length=6, max_length=6)


class RefreshRequest(SharedBaseSchema):
    refresh_token: str = Field(min_length=10)


class ChangePasswordRequest(SharedBaseSchema):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=256)


# ───────────── Ответы ─────────────

class AuthUserDto(SharedBaseSchema):
    id: str
    username: str
    email: EmailStr | None = None
    role: UserRole
    telegram_id: int | None = None
    telegram_username: str | None = None
    two_factor_enabled: bool = False
    last_login_at: datetime | None = None


class TokensResponse(SharedBaseSchema):
    access_token: str
    refresh_token: str
    expires_in: int  # секунды до истечения access
    user: AuthUserDto | None = None
