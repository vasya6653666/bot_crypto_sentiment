"""
Схемы дашборда. Нет своих таблиц — собираются агрегатами над trades/signals/sources.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import BotDecision, RiskLevel, SignalAction


class DashboardKpiResponse(SharedBaseSchema):
    """Шесть основных чисел над дашбордом."""
    total_pnl_usd: float
    total_pnl_change_24h_usd: float
    win_rate_percent: float
    win_rate_window_size: int
    open_positions: int
    max_concurrent_positions: int
    used_budget_usd: float
    total_budget_usd: float


class DashboardActiveTradeDto(SharedBaseSchema):
    """Урезанная запись для блока «Открытые позиции» на дашборде."""
    id: UUID
    token_symbol: str
    token_address: str
    entry_price_usd: float
    current_price_usd: float
    pnl_usd: float
    pnl_percent: float
    partial_tp_taken: bool
    is_dry_run: bool
    opened_at: datetime


class DashboardRecentSignalDto(SharedBaseSchema):
    """Карточка ленты сигналов на дашборде."""
    id: UUID
    analyzed_at: datetime
    token_symbol: str
    token_address: str
    action: SignalAction
    score: float
    confidence: float
    risk_level: RiskLevel
    scam_probability: float
    reasoning: str
    bot_decision: BotDecision


class DashboardPnlPoint(SharedBaseSchema):
    time: str  # либо ISO, либо «HH:MM» — фронт сам отрисует
    pnl_usd: float


class DashboardActionDistribution(SharedBaseSchema):
    action: SignalAction
    count: int
    percentage: float


class DashboardSourceStatusDto(SharedBaseSchema):
    name: str
    status: str  # online | offline | disabled
    metric: str  # человекочитаемая краткая метрика
    last_ok_at: datetime | None = None
    last_error: str | None = None
