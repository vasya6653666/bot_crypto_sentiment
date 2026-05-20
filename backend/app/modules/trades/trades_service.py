"""
Бизнес-логика домена trades.

Включает:
    - сборка списочных DTO с расчётом производных метрик
    - детальный ответ (позиция + события + связанный сигнал)
    - запрос на ручное закрытие → публикация события в Redis для бота
    - выгрузка CSV
"""

from __future__ import annotations

import csv
import io
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_event_bus import CHANNELS, EventBus
from app.modules.signals.signals_models import SignalDecision
from app.modules.trades.trades_calculator import (
    drawdown_from_peak_percent,
    pnl_percent,
)
from app.modules.trades.trades_exceptions import (
    TradeAlreadyClosedError,
    TradeNotFoundError,
)
from app.modules.trades.trades_models import TradePosition
from app.modules.trades.trades_repository import TradesRepository
from app.modules.trades.trades_schemas import (
    TradeAttachedSignalDto,
    TradeDetailDto,
    TradeEventDto,
    TradePositionDto,
)
from app.shared.shared_enums import TradeStatus


class TradesService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TradesRepository(session)
        self.event_bus = EventBus()

    # ───────────── Список ─────────────

    async def list_paginated(
        self,
        *,
        status: str | None,
        q: str | None,
        sort: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[TradePositionDto], int]:
        items, total = await self.repo.list_paginated(
            status=status, q=q, sort=sort, offset=offset, limit=limit
        )
        return [self._to_position_dto(p) for p in items], total

    # ───────────── Детали ─────────────

    async def get_detail(self, position_id: uuid.UUID) -> TradeDetailDto:
        position = await self.repo.get_by_id(position_id)
        if not position:
            raise TradeNotFoundError()

        events = await self.repo.list_events(position_id)
        attached_signal = None
        if position.entry_signal_id:
            signal = await self.session.get(SignalDecision, position.entry_signal_id)
            if signal:
                attached_signal = TradeAttachedSignalDto(
                    id=signal.id,
                    score=signal.ai_score,
                    confidence=signal.ai_confidence,
                    risk_level=signal.ai_risk_level,
                    scam_probability=signal.ai_scam_probability,
                    reasoning=signal.ai_reasoning,
                    red_flags=list(signal.ai_red_flags or []),
                    green_flags=list(signal.ai_green_flags or []),
                )

        return TradeDetailDto(
            position=self._to_position_dto(position),
            events=[
                TradeEventDto(
                    id=e.id,
                    position_id=e.position_id,
                    type=e.type,
                    price_usd=e.price_usd,
                    amount_token=e.amount_token,
                    amount_usd=e.amount_usd,
                    pnl_usd=e.pnl_usd,
                    tx_signature=e.tx_signature,
                    payload=e.payload,
                    created_at=e.created_at,
                )
                for e in events
            ],
            signal=attached_signal,
        )

    # ───────────── Ручное закрытие ─────────────

    async def request_manual_close(self, position_id: uuid.UUID) -> TradePositionDto:
        """
        Помечаем позицию как «запрошено закрытие» через событие в Redis.
        Реальный sell делает бот: он подписан на канал и обрабатывает
        событие в своём цикле (см. этап 5 плана интеграции).

        Здесь мы только публикуем команду — статус позиции не трогаем,
        чтобы не получить рассинхрон с реальным состоянием Solana.
        """
        position = await self.repo.get_by_id(position_id)
        if not position:
            raise TradeNotFoundError()
        if position.status != TradeStatus.OPEN.value:
            raise TradeAlreadyClosedError()

        await self.event_bus.publish(
            CHANNELS.TRADES,
            "manual_close_requested",
            {"id": str(position_id)},
        )
        return self._to_position_dto(position)

    # ───────────── Экспорт ─────────────

    async def export_csv(
        self,
        *,
        from_iso: str | None,
        to_iso: str | None,
        status: str | None,
    ) -> bytes:
        items, _ = await self.repo.list_paginated(
            status=status, q=None, sort="-opened_at", offset=0, limit=10_000
        )
        # фильтр по датам в Python — для простоты, объёмы небольшие
        if from_iso or to_iso:
            from datetime import datetime as _dt

            f = _dt.fromisoformat(from_iso) if from_iso else None
            t = _dt.fromisoformat(to_iso) if to_iso else None
            items = [
                p for p in items
                if (f is None or p.opened_at >= f) and (t is None or p.opened_at <= t)
            ]

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "token_symbol", "token_address",
            "status", "is_dry_run",
            "opened_at", "closed_at",
            "entry_price_usd", "exit_price_usd",
            "entry_amount_usd",
            "realized_pnl_usd", "unrealized_pnl_usd", "pnl_percent",
            "exit_reason",
        ])
        for p in items:
            dto = self._to_position_dto(p)
            writer.writerow([
                str(p.id), p.token_symbol, p.token_address,
                p.status, "1" if p.is_dry_run else "0",
                p.opened_at.isoformat() if p.opened_at else "",
                p.closed_at.isoformat() if p.closed_at else "",
                str(p.entry_price_usd), str(p.exit_price_usd or ""),
                str(p.entry_amount_usd),
                str(p.realized_pnl_usd), str(p.unrealized_pnl_usd),
                f"{dto.pnl_percent:.4f}",
                p.exit_reason or "",
            ])
        return buf.getvalue().encode("utf-8")

    # ───────────── Преобразование ORM → DTO ─────────────

    @staticmethod
    def _to_position_dto(p: TradePosition) -> TradePositionDto:
        # для закрытой позиции «текущая» = exit, для расчётов используем её
        ref_price = p.exit_price_usd if p.exit_price_usd else p.current_price_usd
        return TradePositionDto(
            id=p.id,
            token_address=p.token_address,
            token_symbol=p.token_symbol,
            token_name=p.token_name,
            pair_address=p.pair_address,
            chain=p.chain,
            entry_price_usd=p.entry_price_usd,
            current_price_usd=p.current_price_usd,
            highest_price_usd=p.highest_price_usd,
            entry_amount_usd=p.entry_amount_usd,
            entry_token_amount=p.entry_token_amount,
            tokens_remaining=p.tokens_remaining,
            partial_tp_taken=p.partial_tp_taken,
            realized_pnl_usd=p.realized_pnl_usd or Decimal(0),
            unrealized_pnl_usd=p.unrealized_pnl_usd or Decimal(0),
            pnl_percent=pnl_percent(p.entry_price_usd, ref_price),
            drawdown_from_peak_percent=drawdown_from_peak_percent(
                p.highest_price_usd, p.current_price_usd
            ),
            status=p.status,
            exit_reason=p.exit_reason,
            entry_signal_id=p.entry_signal_id,
            entry_tx_signature=p.entry_tx_signature,
            exit_tx_signature=p.exit_tx_signature,
            is_dry_run=p.is_dry_run,
            opened_at=p.opened_at,
            closed_at=p.closed_at,
            exit_price_usd=p.exit_price_usd,
        )
