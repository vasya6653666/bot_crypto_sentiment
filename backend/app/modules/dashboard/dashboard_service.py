"""
Бизнес-логика дашборда.

Один сервис, который дёргает чужие репозитории и собирает агрегаты.
Не пишет в БД — только читает.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.dashboard.dashboard_schemas import (
    DashboardActionDistribution,
    DashboardActiveTradeDto,
    DashboardKpiResponse,
    DashboardPnlPoint,
    DashboardRecentSignalDto,
    DashboardSourceStatusDto,
)
from app.modules.signals.signals_models import SignalDecision
from app.modules.sources.sources_models import SourceHealthPing
from app.modules.trades.trades_calculator import pnl_percent
from app.modules.trades.trades_models import TradePosition
from app.shared.shared_enums import SignalAction, SourceName, TradeStatus

# Базовые лимиты, пока settings-домен не реализован — отдаём константы из YAML стратегии.
# Эти числа в дашборде используются ТОЛЬКО для отображения «использовано/лимит».
_DEFAULT_TOTAL_BUDGET_USD = 20.0
_DEFAULT_MAX_POSITIONS = 3
_WIN_RATE_WINDOW = 30


class DashboardService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ───────────── KPI ─────────────

    async def get_kpi(self) -> DashboardKpiResponse:
        # Все закрытые сделки — total P&L
        closed = (await self.session.scalars(
            select(TradePosition).where(TradePosition.status != TradeStatus.OPEN.value)
        )).all()
        total_pnl = sum((p.realized_pnl_usd or Decimal(0)) for p in closed)

        # Δ за 24ч: P&L по сделкам, закрытым за последние 24 часа
        cutoff_24h = datetime.now(tz=timezone.utc) - timedelta(hours=24)
        pnl_24h = sum(
            (p.realized_pnl_usd or Decimal(0))
            for p in closed
            if p.closed_at and p.closed_at >= cutoff_24h
        )

        # Win-rate по последним N закрытым
        last_n = sorted(
            closed,
            key=lambda p: p.closed_at or p.opened_at,
            reverse=True,
        )[:_WIN_RATE_WINDOW]
        win_count = sum(1 for p in last_n if (p.realized_pnl_usd or 0) > 0)
        win_rate = (win_count / len(last_n) * 100) if last_n else 0.0

        # Открытые позиции и использованный бюджет
        open_positions = (await self.session.scalars(
            select(TradePosition).where(TradePosition.status == TradeStatus.OPEN.value)
        )).all()
        used_budget = float(sum(p.entry_amount_usd for p in open_positions))

        return DashboardKpiResponse(
            total_pnl_usd=float(total_pnl),
            total_pnl_change_24h_usd=float(pnl_24h),
            win_rate_percent=round(win_rate, 1),
            win_rate_window_size=len(last_n),
            open_positions=len(open_positions),
            max_concurrent_positions=_DEFAULT_MAX_POSITIONS,
            used_budget_usd=used_budget,
            total_budget_usd=_DEFAULT_TOTAL_BUDGET_USD,
        )

    # ───────────── Активные сделки ─────────────

    async def get_active_trades(self, limit: int = 10) -> list[DashboardActiveTradeDto]:
        stmt = (
            select(TradePosition)
            .where(TradePosition.status == TradeStatus.OPEN.value)
            .order_by(desc(TradePosition.opened_at))
            .limit(limit)
        )
        items = (await self.session.scalars(stmt)).all()
        return [
            DashboardActiveTradeDto(
                id=p.id,
                token_symbol=p.token_symbol,
                token_address=p.token_address,
                entry_price_usd=float(p.entry_price_usd),
                current_price_usd=float(p.current_price_usd),
                pnl_usd=float((p.realized_pnl_usd or 0) + (p.unrealized_pnl_usd or 0)),
                pnl_percent=pnl_percent(p.entry_price_usd, p.current_price_usd),
                partial_tp_taken=p.partial_tp_taken,
                is_dry_run=p.is_dry_run,
                opened_at=p.opened_at,
            )
            for p in items
        ]

    # ───────────── Лента сигналов ─────────────

    async def get_recent_signals(self, limit: int = 10) -> list[DashboardRecentSignalDto]:
        stmt = (
            select(SignalDecision)
            .order_by(desc(SignalDecision.analyzed_at))
            .limit(limit)
        )
        items = (await self.session.scalars(stmt)).all()
        return [
            DashboardRecentSignalDto(
                id=s.id,
                analyzed_at=s.analyzed_at,
                token_symbol=s.token_symbol,
                token_address=s.token_address,
                action=s.ai_action,
                score=float(s.ai_score),
                confidence=float(s.ai_confidence),
                risk_level=s.ai_risk_level,
                scam_probability=float(s.ai_scam_probability),
                reasoning=s.ai_reasoning,
                bot_decision=s.bot_decision,
            )
            for s in items
        ]

    # ───────────── P&L-серия ─────────────

    async def get_pnl_series(self, range_: str = "24h") -> list[DashboardPnlPoint]:
        """
        Кумулятивный P&L. range: 24h | 7d | 30d | all.
        Группируем по часам для 24h, иначе по дням.
        """
        bucket = "hour" if range_ == "24h" else "day"
        cutoff = self._range_cutoff(range_)

        stmt = (
            select(TradePosition)
            .where(TradePosition.status != TradeStatus.OPEN.value)
            .order_by(TradePosition.closed_at.asc())
        )
        if cutoff:
            stmt = stmt.where(TradePosition.closed_at >= cutoff)

        rows = (await self.session.scalars(stmt)).all()
        if not rows:
            return []

        cumulative = 0.0
        points: list[DashboardPnlPoint] = []
        prev_label = None
        for p in rows:
            cumulative += float(p.realized_pnl_usd or 0)
            ts = p.closed_at or p.opened_at
            if not ts:
                continue
            label = ts.strftime("%H:%M") if bucket == "hour" else ts.strftime("%Y-%m-%d")
            # Сжимаем: если в одном bucket несколько сделок — оставляем последнюю точку.
            if points and prev_label == label:
                points[-1].pnl_usd = round(cumulative, 4)
                continue
            points.append(DashboardPnlPoint(time=label, pnl_usd=round(cumulative, 4)))
            prev_label = label
        return points

    @staticmethod
    def _range_cutoff(range_: str) -> datetime | None:
        now = datetime.now(tz=timezone.utc)
        if range_ == "24h":
            return now - timedelta(hours=24)
        if range_ == "7d":
            return now - timedelta(days=7)
        if range_ == "30d":
            return now - timedelta(days=30)
        return None

    # ───────────── Распределение AI-решений ─────────────

    async def get_action_distribution(
        self, range_: str = "24h"
    ) -> list[DashboardActionDistribution]:
        cutoff = self._range_cutoff(range_)
        stmt = select(SignalDecision.ai_action)
        if cutoff:
            stmt = stmt.where(SignalDecision.analyzed_at >= cutoff)

        actions = list((await self.session.execute(stmt)).scalars().all())
        total = len(actions)
        if total == 0:
            return [
                DashboardActionDistribution(action=a, count=0, percentage=0.0)
                for a in (SignalAction.BUY, SignalAction.WATCH, SignalAction.SKIP)
            ]
        counter = Counter(actions)
        return [
            DashboardActionDistribution(
                action=a,
                count=int(counter.get(a.value, 0)),
                percentage=round(counter.get(a.value, 0) / total * 100, 1),
            )
            for a in (SignalAction.BUY, SignalAction.WATCH, SignalAction.SKIP)
        ]

    # ───────────── Статус источников ─────────────

    async def get_sources_status(self) -> list[DashboardSourceStatusDto]:
        cutoff = datetime.now(tz=timezone.utc) - timedelta(minutes=10)
        # Берём по одному последнему пингу на источник
        result: list[DashboardSourceStatusDto] = []
        for src in SourceName:
            last = await self.session.scalar(
                select(SourceHealthPing)
                .where(SourceHealthPing.source_name == src.value)
                .order_by(desc(SourceHealthPing.created_at))
                .limit(1)
            )
            if not last:
                result.append(
                    DashboardSourceStatusDto(
                        name=src.value,
                        status="disabled",
                        metric="нет данных",
                    )
                )
                continue

            recent_ok = last.is_ok and last.created_at >= cutoff
            metric = (
                f"latency {last.latency_ms} мс"
                if last.is_ok and last.latency_ms is not None
                else (last.error_message or "нет ответа")[:64]
            )
            result.append(
                DashboardSourceStatusDto(
                    name=src.value,
                    status="online" if recent_ok else "offline",
                    metric=metric,
                    last_ok_at=last.created_at if last.is_ok else None,
                    last_error=None if last.is_ok else last.error_message,
                )
            )
        return result
