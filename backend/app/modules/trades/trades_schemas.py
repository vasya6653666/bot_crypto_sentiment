"""
Pydantic-схемы домена trades. JSON-friendly: Decimal → float
(для UI достаточно, выигрываем в простоте на стороне фронта).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import TradeEventType, TradeStatus


# ───────────── Сделка (карточка списка) ─────────────

class TradePositionDto(SharedBaseSchema):
    id: UUID
    token_address: str
    token_symbol: str
    token_name: str | None = None
    pair_address: str | None = None
    chain: str = "solana"

    entry_price_usd: float
    current_price_usd: float
    highest_price_usd: float
    entry_amount_usd: float
    entry_token_amount: float
    tokens_remaining: float

    partial_tp_taken: bool
    realized_pnl_usd: float
    unrealized_pnl_usd: float
    pnl_percent: float
    drawdown_from_peak_percent: float

    status: TradeStatus
    exit_reason: str | None = None
    entry_signal_id: UUID | None = None
    entry_tx_signature: str | None = None
    exit_tx_signature: str | None = None
    is_dry_run: bool

    opened_at: datetime
    closed_at: datetime | None = None
    exit_price_usd: float | None = None


# ───────────── Событие позиции ─────────────

class TradeEventDto(SharedBaseSchema):
    id: UUID
    position_id: UUID
    type: TradeEventType
    price_usd: float
    amount_token: float | None = None
    amount_usd: float | None = None
    pnl_usd: float | None = None
    tx_signature: str | None = None
    payload: dict | None = None
    created_at: datetime


# ───────────── Привязанный AI-сигнал (опционально) ─────────────

class TradeAttachedSignalDto(SharedBaseSchema):
    id: UUID
    score: float
    confidence: float
    risk_level: str
    scam_probability: float
    reasoning: str
    red_flags: list[str]
    green_flags: list[str]


# ───────────── Детальный ответ ─────────────

class TradeDetailDto(SharedBaseSchema):
    position: TradePositionDto
    events: list[TradeEventDto]
    signal: TradeAttachedSignalDto | None = None
