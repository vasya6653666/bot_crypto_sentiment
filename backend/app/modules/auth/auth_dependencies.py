"""
FastAPI-зависимости домена auth.

`get_current_user` — обязательная авторизация.
`get_current_admin` — только админ.
`get_optional_user` — для эндпоинтов, где авторизация не обязательна.
"""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.core.core_security import decode_jwt
from app.modules.auth.auth_exceptions import (
    ForbiddenRoleError,
    InvalidTokenError,
    UserDisabledError,
)
from app.modules.auth.auth_models import User
from app.modules.auth.auth_repository import AuthRepository
from app.shared.shared_enums import UserRole

_bearer = HTTPBearer(auto_error=False)


def _request_ip(request: Request) -> str | None:
    """Достаёт IP клиента (учитывая X-Forwarded-For за reverse-proxy)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


def _request_ua(request: Request) -> str | None:
    return request.headers.get("user-agent")


async def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_db_session),
) -> User:
    """Извлечь access JWT, проверить, вернуть User."""
    if not creds:
        raise InvalidTokenError("Не передан Bearer-токен")

    try:
        payload = decode_jwt(creds.credentials)
    except Exception as e:
        raise InvalidTokenError() from e

    if payload.get("type") != "access":
        raise InvalidTokenError()

    user_id = payload.get("sub")
    if not user_id:
        raise InvalidTokenError()

    repo = AuthRepository(session)
    try:
        import uuid as _uuid
        user = await repo.get_by_id(_uuid.UUID(user_id))
    except (ValueError, TypeError) as e:
        raise InvalidTokenError() from e

    if not user:
        raise InvalidTokenError()
    if not user.is_active:
        raise UserDisabledError()

    # прокидываем для middleware/audit (request.state.user)
    request.state.user = user
    request.state.ip_address = _request_ip(request)
    request.state.user_agent = _request_ua(request)
    return user


async def get_current_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.ADMIN:
        raise ForbiddenRoleError()
    return user


async def get_optional_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_db_session),
) -> User | None:
    if not creds:
        return None
    try:
        return await get_current_user(request, creds, session)
    except Exception:
        return None
