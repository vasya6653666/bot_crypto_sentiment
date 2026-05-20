"""
Pydantic-схемы домена signals. Decimal → float для удобства фронта.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import BotDecision, RiskLevel, SignalAction


# ───────────── Список ─────────────

class SignalSummaryDto(SharedBaseSchema):
    id: UUID
    analyzed_at: datetime
    token_address: str
    token_symbol: str
    token_age_minutes: float

    action: SignalAction = Field(alias="action")
    score: float
    confidence: float
    risk_level: RiskLevel
    scam_probability: float
    reasoning: str

    bot_decision: BotDecision
    bot_decision_reason: str | None = None
    final_pnl_usd: float | None = None


# ───────────── Snapshot токена ─────────────

class SignalTokenSnapshotDto(SharedBaseSchema):
    liquidity_usd: float
    volume_5m_usd: float
    volume_1h_usd: float
    volume_24h_usd: float
    txns_5m_buys: int
    txns_5m_sells: int
    txns_24h_buys: int
    txns_24h_sells: int
    buy_sell_ratio_24h: float
    holders_count: int | None = None
    price_change_5m: float
    price_change_1h: float
    price_change_24h: float
    pair_created_at: datetime
    mentions_telegram: int
    mentions_reddit: int


# ───────────── Детали ─────────────

class SignalDetailDto(SignalSummaryDto):
    red_flags: list[str]
    green_flags: list[str]
    raw_response: dict
    prompt_version_id: UUID | None = None
    snapshot: SignalTokenSnapshotDto


# ───────────── Тестовый прогон ─────────────

class SignalsTestRequest(SharedBaseSchema):
    token_address: str = Field(min_length=1, max_length=128)
