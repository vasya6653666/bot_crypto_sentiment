"""
HTTP-эндпоинты домена signals.

GET  /api/v1/signals          — список AI-решений с фильтрами
GET  /api/v1/signals/{id}     — детали + snapshot + сырой JSON Claude
POST /api/v1/signals/test     — тестовый прогон промпта (заглушка пока)
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.core.core_pagination import Page, PageParams
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.signals.signals_exceptions import TestNotImplementedError
from app.modules.signals.signals_schemas import (
    SignalDetailDto,
    SignalSummaryDto,
    SignalsTestRequest,
)
from app.modules.signals.signals_service import SignalsService

router = APIRouter(
    prefix="/signals",
    tags=["signals"],
    dependencies=[Depends(get_current_user)],
)


def _split_csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    parts = [p.strip() for p in value.split(",") if p.strip()]
    return parts or None


@router.get("", response_model=Page[SignalSummaryDto], summary="Список AI-сигналов")
async def list_signals(
    page_params: PageParams = Depends(),
    action: str | None = Query(None, description="CSV: BUY,WATCH,SKIP"),
    risk: str | None = Query(None, description="CSV: LOW,MEDIUM,HIGH,EXTREME"),
    score_min: float | None = Query(None, ge=0, le=1, alias="score_min"),
    score_max: float | None = Query(None, ge=0, le=1, alias="score_max"),
    q: str | None = Query(None),
    from_: str | None = Query(None, alias="from"),
    to: str | None = Query(None),
    session: AsyncSession = Depends(get_db_session),
) -> Page[SignalSummaryDto]:
    service = SignalsService(session)
    items, total = await service.list_paginated(
        actions=_split_csv(action),
        risks=_split_csv(risk),
        score_min=score_min,
        score_max=score_max,
        q=q,
        from_iso=from_,
        to_iso=to,
        offset=page_params.offset,
        limit=page_params.limit,
    )
    return Page.of(items, total, page_params)


@router.post(
    "/test",
    response_model=SignalDetailDto,
    summary="Тестовый прогон через текущий промпт (без покупки)",
)
async def test_signal(
    payload: SignalsTestRequest,
    session: AsyncSession = Depends(get_db_session),  # noqa: ARG001
) -> SignalDetailDto:
    # Реализация требует доступа к analyzer'у бота и dexscreener-клиенту,
    # которые живут в процессе бота. Подключим в этапе 6.3.1 после event-bus команды.
    raise TestNotImplementedError(
        message=f"Запрос принят, но прогон ещё не реализован (token={payload.token_address[:12]}…)"
    )


@router.get("/{decision_id}", response_model=SignalDetailDto, summary="Детали сигнала")
async def get_signal(
    decision_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> SignalDetailDto:
    service = SignalsService(session)
    return await service.get_detail(decision_id)
