"""
HTTP-эндпоинты домена trades.

GET    /api/v1/trades                — список (фильтры status, q, sort + page/pageSize)
GET    /api/v1/trades/{id}           — детали + события + AI-сигнал
GET    /api/v1/trades/{id}/events    — только события
POST   /api/v1/trades/{id}/close     — запрос на ручное закрытие
GET    /api/v1/trades/export         — CSV-выгрузка
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.core.core_pagination import Page, PageParams
from app.modules.audit.audit_service import audit_action
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.auth.auth_models import User
from app.modules.trades.trades_schemas import (
    TradeDetailDto,
    TradeEventDto,
    TradePositionDto,
)
from app.modules.trades.trades_service import TradesService

router = APIRouter(
    prefix="/trades",
    tags=["trades"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=Page[TradePositionDto], summary="Список сделок")
async def list_trades(
    page_params: PageParams = Depends(),
    status: str | None = Query(None, description="open / closed"),
    q: str | None = Query(None, description="Поиск по символу или адресу"),
    sort: str | None = Query("-opened_at"),
    session: AsyncSession = Depends(get_db_session),
) -> Page[TradePositionDto]:
    service = TradesService(session)
    items, total = await service.list_paginated(
        status=status,
        q=q,
        sort=sort,
        offset=page_params.offset,
        limit=page_params.limit,
    )
    return Page.of(items, total, page_params)


@router.get("/export", summary="Экспорт сделок в CSV")
async def export_trades(
    from_: str | None = Query(None, alias="from"),
    to: str | None = Query(None),
    status: str | None = Query(None),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    service = TradesService(session)
    csv_bytes = await service.export_csv(from_iso=from_, to_iso=to, status=status)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="trades.csv"'},
    )


@router.get("/{position_id}", response_model=TradeDetailDto, summary="Детали сделки")
async def get_trade(
    position_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> TradeDetailDto:
    service = TradesService(session)
    return await service.get_detail(position_id)


@router.get(
    "/{position_id}/events",
    response_model=list[TradeEventDto],
    summary="События по сделке",
)
async def get_trade_events(
    position_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> list[TradeEventDto]:
    service = TradesService(session)
    detail = await service.get_detail(position_id)
    return detail.events


@router.post(
    "/{position_id}/close",
    response_model=TradePositionDto,
    summary="Запрос на ручное закрытие позиции",
)
async def close_trade(
    position_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> TradePositionDto:
    service = TradesService(session)
    result = await service.request_manual_close(position_id)
    await audit_action(
        user_id=user.id, action="trades.manual_close",
        entity_type="position", entity_id=str(position_id),
        payload_after={"tokenSymbol": result.token_symbol},
        ip_address=getattr(request.state, "ip_address", None),
        user_agent=getattr(request.state, "user_agent", None),
    )
    return result
