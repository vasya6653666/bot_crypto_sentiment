"""
Бизнес-логика домена auth: login / refresh-rotation / logout / 2FA / change_password.

Сервис не знает про FastAPI: ему передают данные, он работает с БД и возвращает DTO.
"""

from __future__ import annotations

import datetime as dt
from datetime import datetime, timezone

import pyotp
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_security import (
    access_token_expires_at,
    decode_jwt,
    encode_jwt,
    hash_password,
    make_jti,
    password_needs_rehash,
    refresh_token_expires_at,
    verify_password,
)
from app.modules.auth.auth_exceptions import (
    InvalidCredentialsError,
    InvalidTokenError,
    RateLimitedError,
    TwoFactorFailedError,
    TwoFactorRequiredError,
    UserDisabledError,
)
from app.modules.auth.auth_models import LoginAttempt, RefreshToken, User
from app.modules.auth.auth_repository import AuthRepository
from app.modules.auth.auth_schemas import AuthUserDto, TokensResponse
from app.settings_app import get_settings

# жёсткий лимит количества неудач за окно времени с одного IP
_LOGIN_RATE_LIMIT_FAILURES = 5
_LOGIN_RATE_LIMIT_WINDOW_MIN = 5


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = AuthRepository(session)

    # ───────────────── Public API ─────────────────

    async def login(
        self,
        *,
        username: str,
        password: str,
        totp_code: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> TokensResponse:
        """Логин по паролю. Возвращает access+refresh tokens."""
        await self._enforce_rate_limit(ip_address)

        user = await self.repo.get_by_username(username)
        # одинаковая ошибка для unknown user / wrong password — чтобы не палить факт регистрации
        if user is None or not verify_password(password, user.password_hash):
            await self._record_attempt(username, success=False, reason="bad_credentials",
                                       ip=ip_address, ua=user_agent)
            raise InvalidCredentialsError()

        if not user.is_active:
            await self._record_attempt(username, success=False, reason="disabled",
                                       ip=ip_address, ua=user_agent)
            raise UserDisabledError()

        if user.totp_enabled:
            if not totp_code:
                # факт логина не записываем — просто просим код
                raise TwoFactorRequiredError()
            if not self._verify_totp(user.totp_secret, totp_code):
                await self._record_attempt(username, success=False, reason="2fa_failed",
                                           ip=ip_address, ua=user_agent)
                raise TwoFactorFailedError()

        # автоматический rehash, если параметры argon2 устарели
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        now = datetime.now(tz=timezone.utc)
        await self.repo.update_last_login(user.id, now)
        await self._record_attempt(username, success=True, reason=None,
                                   ip=ip_address, ua=user_agent)

        return await self._issue_token_pair(user, ip_address, user_agent)

    async def refresh(
        self,
        refresh_token: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> TokensResponse:
        """Refresh-rotation: старый токен отзывается, выдаётся новая пара."""
        try:
            payload = decode_jwt(refresh_token)
        except Exception as e:
            raise InvalidTokenError() from e

        if payload.get("type") != "refresh":
            raise InvalidTokenError()

        jti = payload.get("jti")
        if not jti:
            raise InvalidTokenError()

        record = await self.repo.get_refresh_by_jti(jti)
        if not record or record.revoked_at is not None:
            raise InvalidTokenError()

        now = datetime.now(tz=timezone.utc)
        if record.expires_at <= now:
            raise InvalidTokenError()

        user = await self.repo.get_by_id(record.user_id)
        if not user or not user.is_active:
            raise InvalidTokenError()

        # выпускаем новую пару, старый refresh помечаем как заменённый
        new_pair = await self._issue_token_pair(user, ip_address, user_agent)
        # вытащим jti нового refresh — он в БД был сохранён, нам нужно его jti для replaced_by
        # проще: перепарсим только что выпущенный refresh
        new_payload = decode_jwt(new_pair.refresh_token)
        await self.repo.revoke_refresh(jti, replaced_by=new_payload["jti"], now=now)
        return new_pair

    async def logout(self, refresh_token: str | None) -> None:
        """Опциональный логаут: отзывает refresh, если он передан."""
        if not refresh_token:
            return
        try:
            payload = decode_jwt(refresh_token)
            jti = payload.get("jti")
            if jti:
                await self.repo.revoke_refresh(
                    jti, replaced_by=None, now=datetime.now(tz=timezone.utc)
                )
        except Exception:
            # битый refresh — молча игнорируем; сервер всё равно очистил клиентскую сессию
            return

    async def change_password(self, user: User, current: str, new: str) -> None:
        if not verify_password(current, user.password_hash):
            raise InvalidCredentialsError("Текущий пароль неверный")
        user.password_hash = hash_password(new)
        await self.session.flush()

    async def get_user_dto(self, user: User) -> AuthUserDto:
        return AuthUserDto.model_validate(
            {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "role": user.role,
                "telegram_id": user.telegram_id,
                "telegram_username": user.telegram_username,
                "two_factor_enabled": user.totp_enabled,
                "last_login_at": user.last_login_at,
            }
        )

    # ───────────────── Internals ─────────────────

    async def _issue_token_pair(
        self,
        user: User,
        ip_address: str | None,
        user_agent: str | None,
    ) -> TokensResponse:
        access_jti = make_jti()
        refresh_jti = make_jti()

        access_exp = access_token_expires_at()
        refresh_exp = refresh_token_expires_at()

        access_token = encode_jwt(
            {
                "sub": str(user.id),
                "role": user.role.value if hasattr(user.role, "value") else str(user.role),
                "type": "access",
                "jti": access_jti,
                "exp": int(access_exp.timestamp()),
                "iat": int(datetime.now(tz=timezone.utc).timestamp()),
            }
        )
        refresh_token = encode_jwt(
            {
                "sub": str(user.id),
                "type": "refresh",
                "jti": refresh_jti,
                "exp": int(refresh_exp.timestamp()),
                "iat": int(datetime.now(tz=timezone.utc).timestamp()),
            }
        )

        await self.repo.save_refresh(
            RefreshToken(
                jti=refresh_jti,
                user_id=user.id,
                issued_at=datetime.now(tz=timezone.utc),
                expires_at=refresh_exp,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        )

        settings = get_settings()
        return TokensResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.app_access_token_ttl_min * 60,
            user=await self.get_user_dto(user),
        )

    @staticmethod
    def _verify_totp(secret: str | None, code: str) -> bool:
        if not secret:
            return False
        try:
            return pyotp.TOTP(secret).verify(code, valid_window=1)
        except Exception:
            return False

    async def _record_attempt(
        self,
        username: str,
        *,
        success: bool,
        reason: str | None,
        ip: str | None,
        ua: str | None,
    ) -> None:
        await self.repo.log_login_attempt(
            LoginAttempt(
                username_attempted=username,
                success=success,
                failure_reason=reason,
                ip_address=ip,
                user_agent=(ua or "")[:512] or None,
            )
        )

    async def _enforce_rate_limit(self, ip_address: str | None) -> None:
        if not ip_address:
            return
        since = datetime.now(tz=timezone.utc) - dt.timedelta(minutes=_LOGIN_RATE_LIMIT_WINDOW_MIN)
        failures = await self.repo.count_recent_failures(ip_address, since)
        if failures >= _LOGIN_RATE_LIMIT_FAILURES:
            raise RateLimitedError()
