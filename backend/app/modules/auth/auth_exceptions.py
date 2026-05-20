"""Доменные исключения авторизации с machine-readable кодами для UI."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class InvalidCredentialsError(AppException):
    code = "auth.invalid_credentials"
    status = status.HTTP_401_UNAUTHORIZED
    message = "Неверный логин или пароль"


class TwoFactorRequiredError(AppException):
    code = "auth.totp_required"
    status = status.HTTP_401_UNAUTHORIZED
    message = "Требуется код двухфакторной аутентификации"


class TwoFactorFailedError(AppException):
    code = "auth.totp_failed"
    status = status.HTTP_401_UNAUTHORIZED
    message = "Неверный код 2FA"


class UserDisabledError(AppException):
    code = "auth.disabled"
    status = status.HTTP_403_FORBIDDEN
    message = "Учётная запись отключена"


class RateLimitedError(AppException):
    code = "auth.rate_limited"
    status = status.HTTP_429_TOO_MANY_REQUESTS
    message = "Слишком много попыток входа. Подождите несколько минут."


class InvalidTokenError(AppException):
    code = "auth.invalid_token"
    status = status.HTTP_401_UNAUTHORIZED
    message = "Невалидный или просроченный токен"


class ForbiddenRoleError(AppException):
    code = "auth.forbidden_role"
    status = status.HTTP_403_FORBIDDEN
    message = "Недостаточно прав"
