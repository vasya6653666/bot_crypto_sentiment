"""
Async-обёртка над БД-слоем для бота.

Совместимость с предыдущим API: оставлены классы Trade и Portfolio, чтобы
наследование/импорты в трёх местах в main.py не ломались. Внутри они
делегируют всё в BotDataAccess, который ходит в Postgres + Redis.

Старый JSON-файл `data/trades.json` больше не используется как источник правды,
но можно оставить как backup-снапшот.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from src.utils.bot_data_access import (
    BotDataAccess,
    get_bot_data_access,
)
from app.shared.shared_enums import TradeStatus

CloseReason = Literal["closed_tp", "closed_sl", "closed_manual", "closed_trailing"]
_REASON_TO_STATUS: dict[str, TradeStatus] = {
    "closed_tp": TradeStatus.CLOSED_TP,
    "closed_sl": TradeStatus.CLOSED_SL,
    "closed_trailing": TradeStatus.CLOSED_TRAILING,
    "closed_manual": TradeStatus.CLOSED_MANUAL,
}


@dataclass
class Trade:
    """
    Лёгкое представление сделки для бизнес-логики бота.
    Это не ORM-объект, а DTO; держится в памяти на цикл сканирования.
    """
    id: uuid.UUID
    token_address: str
    token_symbol: str
    entry_price_usd: float
    amount_tokens: float
    position_usd: float
    entry_tx: str
    timestamp: str
    status: str
    exit_price_usd: float = 0.0
    exit_tx: str = ""
    pnl_usd: float = 0.0
    sentiment_score: float = 0.0
    analysis_summary: str = ""
    highest_price_usd: float = 0.0
    partial_taken: bool = False
    amount_remaining: float = 0.0


def _orm_to_trade(orm) -> Trade:
    return Trade(
        id=orm.id,
        token_address=orm.token_address,
        token_symbol=orm.token_symbol,
        entry_price_usd=float(orm.entry_price_usd),
        amount_tokens=float(orm.entry_token_amount),
        position_usd=float(orm.entry_amount_usd),
        entry_tx=orm.entry_tx_signature or "",
        timestamp=orm.opened_at.isoformat() if orm.opened_at else "",
        status=orm.status,
        exit_price_usd=float(orm.exit_price_usd or 0),
        exit_tx=orm.exit_tx_signature or "",
        pnl_usd=float(orm.realized_pnl_usd or 0),
        sentiment_score=0.0,
        analysis_summary="",
        highest_price_usd=float(orm.highest_price_usd or 0),
        partial_taken=bool(orm.partial_tp_taken),
        amount_remaining=float(orm.tokens_remaining or 0),
    )


class Portfolio:
    """
    Async-обёртка над БД. Совместима с прошлым API (open_trades, total_pnl_usd, ...),
    но методы, изменяющие состояние, теперь async.

    Кешируется список открытых позиций — обновляется при каждом цикле бота.
    """

    def __init__(self, data_access: BotDataAccess | None = None) -> None:
        self._data = data_access or get_bot_data_access()
        self._open_cache: list[Trade] = []
        self._total_pnl_usd: float = 0.0
        self._total_invested_usd: float = 0.0

    # ─── Совместимость со старым кодом ───

    @property
    def trades(self) -> list[Trade]:
        return list(self._open_cache)

    @property
    def open_trades(self) -> list[Trade]:
        return [t for t in self._open_cache if t.status == TradeStatus.OPEN.value]

    @property
    def open_positions_value(self) -> float:
        return sum(t.position_usd for t in self.open_trades)

    @property
    def total_pnl_usd(self) -> float:
        return self._total_pnl_usd

    @property
    def total_invested_usd(self) -> float:
        return self._total_invested_usd

    # ─── Async-операции ───

    async def refresh(self) -> None:
        """Подтянуть актуальное состояние из БД (вызывается ботом каждый цикл)."""
        positions = await self._data.trades.list_open()
        self._open_cache = [_orm_to_trade(p) for p in positions]
        self._total_pnl_usd = await self._data.trades.total_pnl_usd()
        self._total_invested_usd = sum(p.position_usd for p in self._open_cache)

    async def open_position(
        self,
        *,
        token_address: str,
        token_symbol: str,
        token_name: str | None,
        pair_address: str | None,
        entry_price_usd: float,
        amount_tokens: float,
        amount_usd: float,
        sentiment_score: float,
        analysis_summary: str,
        entry_tx: str,
        is_dry_run: bool,
        signal_decision_id: uuid.UUID | None,
    ) -> Trade:
        position = await self._data.trades.open_position(
            token_address=token_address,
            token_symbol=token_symbol,
            token_name=token_name,
            pair_address=pair_address,
            entry_price_usd=entry_price_usd,
            amount_tokens=amount_tokens,
            amount_usd=amount_usd,
            sentiment_score=sentiment_score,
            analysis_summary=analysis_summary,
            entry_tx_signature=entry_tx if entry_tx and entry_tx != "DRY_RUN" else None,
            is_dry_run=is_dry_run,
            signal_decision_id=signal_decision_id,
        )
        trade = _orm_to_trade(position)
        trade.sentiment_score = sentiment_score
        trade.analysis_summary = analysis_summary[:200]
        self._open_cache.append(trade)
        self._total_invested_usd += amount_usd
        return trade

    async def update_position_price(
        self,
        position_id: uuid.UUID,
        *,
        current_price_usd: float,
        highest_price_usd: float,
    ) -> None:
        # Находим позицию в кеше для расчёта unrealized
        cached = next((t for t in self._open_cache if t.id == position_id), None)
        unrealized = 0.0
        if cached and cached.entry_price_usd > 0:
            tokens_left = cached.amount_remaining or cached.amount_tokens
            unrealized = (current_price_usd - cached.entry_price_usd) * tokens_left

        await self._data.trades.update_price(
            position_id,
            current_price_usd=current_price_usd,
            highest_price_usd=highest_price_usd,
            unrealized_pnl_usd=unrealized,
        )
        if cached:
            cached.highest_price_usd = highest_price_usd

    async def record_partial_tp(
        self,
        trade: Trade,
        *,
        price_usd: float,
        amount_token: float,
        tx_signature: str | None,
    ) -> None:
        amount_usd = price_usd * amount_token
        pnl_usd = (price_usd - trade.entry_price_usd) * amount_token
        await self._data.trades.record_partial_tp(
            trade.id,
            price_usd=price_usd,
            amount_token=amount_token,
            amount_usd=amount_usd,
            pnl_usd=pnl_usd,
            tx_signature=tx_signature,
        )
        trade.partial_taken = True
        trade.amount_remaining = max(0.0, trade.amount_tokens - amount_token)
        trade.pnl_usd += pnl_usd
        self._total_pnl_usd += pnl_usd

    async def close_position(
        self,
        trade: Trade,
        *,
        exit_price_usd: float,
        exit_tx: str,
        reason: CloseReason,
    ) -> Trade:
        tokens_to_sell = trade.amount_remaining if trade.partial_taken else trade.amount_tokens
        amount_usd = exit_price_usd * tokens_to_sell
        pnl_usd = (exit_price_usd - trade.entry_price_usd) * tokens_to_sell

        status = _REASON_TO_STATUS[reason]
        await self._data.trades.close_position(
            trade.id,
            exit_price_usd=exit_price_usd,
            exit_amount_token=tokens_to_sell,
            exit_amount_usd=amount_usd,
            pnl_usd=pnl_usd,
            status=status,
            exit_reason=reason,
            exit_tx_signature=exit_tx if exit_tx and exit_tx != "DRY_RUN" else None,
        )

        trade.status = status.value
        trade.exit_price_usd = exit_price_usd
        trade.exit_tx = exit_tx
        trade.pnl_usd += pnl_usd
        self._total_pnl_usd += pnl_usd

        # Удаляем из кеша открытых
        self._open_cache = [t for t in self._open_cache if t.id != trade.id]
        return trade
