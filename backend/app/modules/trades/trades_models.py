"""
ORM-модели домена trades.

Таблицы:
    trades_positions — открытые/закрытые позиции
    trades_events    — хронология (entry, partial_tp, take_profit, stop_loss, ...)
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.shared_base_model import (
    SharedBaseModel,
    TimestampMixin,
    UuidPrimaryKeyMixin,
)
from app.shared.shared_enums import TradeEventType, TradeStatus


class TradePosition(UuidPrimaryKeyMixin, TimestampMixin, SharedBaseModel):
    __tablename__ = "trades_positions"
    __table_args__ = (
        Index("ix_trades_positions_status_opened_at", "status", "opened_at"),
        Index("ix_trades_positions_token_address", "token_address"),
    )

    token_address: Mapped[str] = mapped_column(String(64), nullable=False)
    token_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    token_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    chain: Mapped[str] = mapped_column(String(16), nullable=False, default="solana")
    pair_address: Mapped[str | None] = mapped_column(String(64), nullable=True)

    entry_price_usd: Mapped[Decimal] = mapped_column(Numeric(38, 18), nullable=False)
    entry_amount_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    entry_token_amount: Mapped[Decimal] = mapped_column(Numeric(38, 8), nullable=False)

    current_price_usd: Mapped[Decimal] = mapped_column(Numeric(38, 18), nullable=False)
    highest_price_usd: Mapped[Decimal] = mapped_column(Numeric(38, 18), nullable=False)

    partial_tp_taken: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tokens_remaining: Mapped[Decimal] = mapped_column(Numeric(38, 8), nullable=False)

    realized_pnl_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False, default=0)
    unrealized_pnl_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False, default=0)

    status: Mapped[TradeStatus] = mapped_column(
        String(32), nullable=False, default=TradeStatus.OPEN.value
    )
    entry_signal_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals_decisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    exit_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_tx_signature: Mapped[str | None] = mapped_column(String(128), nullable=True)
    exit_tx_signature: Mapped[str | None] = mapped_column(String(128), nullable=True)

    is_dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_price_usd: Mapped[Decimal | None] = mapped_column(Numeric(38, 18), nullable=True)


class TradeEvent(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "trades_events"
    __table_args__ = (Index("ix_trades_events_position", "position_id", "created_at"),)

    position_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("trades_positions.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[TradeEventType] = mapped_column(String(32), nullable=False)
    price_usd: Mapped[Decimal] = mapped_column(Numeric(38, 18), nullable=False)
    amount_token: Mapped[Decimal | None] = mapped_column(Numeric(38, 8), nullable=True)
    amount_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    pnl_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    tx_signature: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
