"""
HTTP-эндпоинты домена subscribers.

GET    /api/v1/subscribers                    — список + поиск + пагинация
PATCH  /api/v1/subscribers/{chatId}           — обновить флаги
DELETE /api/v1/subscribers/{chatId}           — удалить
GET    /api/v1/subscribers/stats              — статистика
POST   /api/v1/subscribers/broadcast          — массовая рассылка
GET    /api/v1/subscribers/broadcast/{id}     — детали рассылки
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.core.core_pagination import Page, PageParams
from app.modules.audit.audit_service import audit_action
from app.modules.auth.auth_dependencies import get_current_admin, get_current_user
from app.modules.auth.auth_models import User
from app.modules.subscribers.subscribers_schemas import (
    BroadcastDetailDto,
    BroadcastDto,
    BroadcastRequest,
    SubscriberDto,
    SubscriberPatchRequest,
    SubscribersStatsDto,
)
from app.modules.subscribers.subscribers_service import SubscribersService

router = APIRouter(
    prefix="/subscribers",
    tags=["subscribers"],
    dependencies=[Depends(get_current_user)],
)


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    return (
        getattr(request.state, "ip_address", None),
        getattr(request.state, "user_agent", None),
    )


@router.get("/stats", response_model=SubscribersStatsDto, summary="Сводная статистика")
async def get_stats(session: AsyncSession = Depends(get_db_session)) -> SubscribersStatsDto:
    return await SubscribersService(session).stats()


@router.get("", response_model=Page[SubscriberDto], summary="Список подписчиков")
async def list_subscribers(
    page_params: PageParams = Depends(),
    q: str | None = Query(None, description="Поиск по нику / имени / фамилии"),
    only_active: bool = Query(False, alias="onlyActive"),
    session: AsyncSession = Depends(get_db_session),
) -> Page[SubscriberDto]:
    items, total = await SubscribersService(session).list_paginated(
        q=q, only_active=only_active, offset=page_params.offset, limit=page_params.limit
    )
    return Page.of(items, total, page_params)


@router.patch(
    "/{chat_id}",
    response_model=SubscriberDto,
    summary="Обновить подписчика",
    status_code=status.HTTP_200_OK,
)
async def patch_subscriber(
    chat_id: int,
    payload: SubscriberPatchRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> SubscriberDto:
    result = await SubscribersService(session).patch(chat_id, payload)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=admin.id, action="subscribers.patch",
        entity_type="subscriber", entity_id=str(chat_id),
        payload_after=payload.model_dump(exclude_none=True),
        ip_address=ip, user_agent=ua,
    )
    return result


@router.delete(
    "/{chat_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить подписчика",
)
async def delete_subscriber(
    chat_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> None:
    await SubscribersService(session).delete(chat_id)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=admin.id, action="subscribers.delete",
        entity_type="subscriber", entity_id=str(chat_id),
        ip_address=ip, user_agent=ua,
    )


@router.post(
    "/broadcast",
    response_model=BroadcastDto,
    summary="Массовая рассылка",
)
async def broadcast(
    payload: BroadcastRequest,
    request: Request,
    user: User = Depends(get_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> BroadcastDto:
    result = await SubscribersService(session).broadcast(
        text=payload.text,
        only_admins=payload.only_admins,
        created_by_user_id=user.id,
    )
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action="subscribers.broadcast",
        entity_type="broadcast", entity_id=str(result.id),
        payload_after={
            "onlyAdmins": payload.only_admins,
            "recipientsTotal": result.recipients_total,
            "delivered": result.recipients_delivered,
            "failed": result.recipients_failed,
            "textLength": len(payload.text),
        },
        ip_address=ip, user_agent=ua,
    )
    return result


@router.get(
    "/broadcast/{broadcast_id}",
    response_model=BroadcastDetailDto,
    summary="Детали рассылки",
)
async def get_broadcast(
    broadcast_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> BroadcastDetailDto:
    return await SubscribersService(session).get_broadcast(broadcast_id)
