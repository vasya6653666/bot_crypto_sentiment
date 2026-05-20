"""
HTTP-эндпоинты домена auth.

POST /api/v1/auth/login        — выдача access+refresh
POST /api/v1/auth/refresh      — refresh-rotation
POST /api/v1/auth/logout       — отзыв refresh
GET  /api/v1/auth/me           — текущий пользователь
POST /api/v1/auth/me/password  — смена пароля
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.auth.auth_models import User
from app.modules.auth.auth_schemas import (
    AuthUserDto,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokensResponse,
)
from app.modules.auth.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


def _ua(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post(
    "/login",
    response_model=TokensResponse,
    status_code=status.HTTP_200_OK,
    summary="Вход по логину и паролю",
)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokensResponse:
    service = AuthService(session)
    response = await service.login(
        username=payload.username,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=_ip(request),
        user_agent=_ua(request),
    )
    await session.commit()
    return response


@router.post(
    "/refresh",
    response_model=TokensResponse,
    summary="Обновить access по refresh",
)
async def refresh(
    payload: RefreshRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokensResponse:
    service = AuthService(session)
    response = await service.refresh(
        payload.refresh_token,
        ip_address=_ip(request),
        user_agent=_ua(request),
    )
    await session.commit()
    return response


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Отозвать refresh-токен",
)
async def logout(
    payload: RefreshRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> None:
    service = AuthService(session)
    await service.logout(payload.refresh_token if payload else None)
    await session.commit()


@router.get(
    "/me",
    response_model=AuthUserDto,
    summary="Текущий пользователь",
)
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> AuthUserDto:
    service = AuthService(session)
    return await service.get_user_dto(user)


@router.post(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Смена своего пароля",
)
async def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    service = AuthService(session)
    await service.change_password(user, payload.current_password, payload.new_password)
    await session.commit()
