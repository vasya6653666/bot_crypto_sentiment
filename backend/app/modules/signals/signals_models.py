"""
ORM-модели домена signals.

Таблицы:
    signals_decisions       — каждое AI-решение по токену + что решил бот
    signals_token_snapshots — метрики токена в момент анализа (что отправили в Claude)
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.shared_base_model import (
    SharedBaseModel,
    UuidPrimaryKeyMixin,
)
from app.shared.shared_enums import BotDecision, RiskLevel, SignalAction


class SignalDecision(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "signals_decisions"
    __table_args__ = (
        Index("ix_signals_analyzed_at", "analyzed_at"),
        Index("ix_signals_token_address", "token_address"),
        Index("ix_signals_action_score", "ai_action", "ai_score"),
    )

    token_address: Mapped[str] = mapped_column(String(64), nullable=False)
    token_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    token_age_minutes: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    ai_action: Mapped[SignalAction] = mapped_column(String(16), nullable=False)
    ai_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    ai_confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    ai_risk_level: Mapped[RiskLevel] = mapped_column(String(16), nullable=False)
    ai_scam_probability: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    ai_reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    ai_red_flags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    ai_green_flags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    ai_raw_response: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ai_prompt_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("settings_ai_prompt_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    bot_decision: Mapped[BotDecision] = mapped_column(String(32), nullable=False)
    bot_decision_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linked_position_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        # FK уберём чтобы не было циклической миграции, проверка на уровне приложения
        nullable=True,
    )


class SignalTokenSnapshot(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "signals_token_snapshots"

    decision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals_decisions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    liquidity_usd: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    volume_5m_usd: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    volume_1h_usd: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    volume_24h_usd: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)

    txns_5m_buys: Mapped[int] = mapped_column(Integer, nullable=False)
    txns_5m_sells: Mapped[int] = mapped_column(Integer, nullable=False)
    txns_24h_buys: Mapped[int] = mapped_column(Integer, nullable=False)
    txns_24h_sells: Mapped[int] = mapped_column(Integer, nullable=False)
    buy_sell_ratio_24h: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)

    holders_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_change_5m: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    price_change_1h: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    price_change_24h: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    pair_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    mentions_telegram: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mentions_reddit: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    raw_metrics: Mapped[dict] = mapped_column(JSONB, nullable=False)
