"""
HTTP-эндпоинты дашборда. Все требуют авторизации.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.dashboard.dashboard_schemas import (
    DashboardActionDistribution,
    DashboardActiveTradeDto,
    DashboardKpiResponse,
    DashboardPnlPoint,
    DashboardRecentSignalDto,
    DashboardSourceStatusDto,
)
from app.modules.dashboard.dashboard_service import DashboardService

router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"],
    dependencies=[Depends(get_current_user)],
)

RangeT = Literal["24h", "7d", "30d", "all"]


@router.get("/kpi", response_model=DashboardKpiResponse)
async def get_kpi(session: AsyncSession = Depends(get_db_session)) -> DashboardKpiResponse:
    return await DashboardService(session).get_kpi()


@router.get("/active-trades", response_model=list[DashboardActiveTradeDto])
async def get_active_trades(
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_db_session),
) -> list[DashboardActiveTradeDto]:
    return await DashboardService(session).get_active_trades(limit)


@router.get("/recent-signals", response_model=list[DashboardRecentSignalDto])
async def get_recent_signals(
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_db_session),
) -> list[DashboardRecentSignalDto]:
    return await DashboardService(session).get_recent_signals(limit)


@router.get("/pnl-series", response_model=list[DashboardPnlPoint])
async def get_pnl_series(
    range: RangeT = Query("24h"),
    session: AsyncSession = Depends(get_db_session),
) -> list[DashboardPnlPoint]:
    return await DashboardService(session).get_pnl_series(range)


@router.get("/action-distribution", response_model=list[DashboardActionDistribution])
async def get_action_distribution(
    range: RangeT = Query("24h"),
    session: AsyncSession = Depends(get_db_session),
) -> list[DashboardActionDistribution]:
    return await DashboardService(session).get_action_distribution(range)


@router.get("/sources-status", response_model=list[DashboardSourceStatusDto])
async def get_sources_status(
    session: AsyncSession = Depends(get_db_session),
) -> list[DashboardSourceStatusDto]:
    return await DashboardService(session).get_sources_status()
