"""
Доступ к таблицам signals_decisions и signals_token_snapshots.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.signals.signals_models import (
    SignalDecision,
    SignalTokenSnapshot,
)
from app.shared.shared_base_repository import SharedBaseRepository


class SignalsRepository(SharedBaseRepository[SignalDecision]):
    model = SignalDecision

    @staticmethod
    def _apply_filters(
        stmt,
        *,
        actions: list[str] | None,
        risks: list[str] | None,
        score_min: float | None,
        score_max: float | None,
        q: str | None,
        from_iso: str | None,
        to_iso: str | None,
    ):
        if actions:
            stmt = stmt.where(SignalDecision.ai_action.in_(actions))
        if risks:
            stmt = stmt.where(SignalDecision.ai_risk_level.in_(risks))
        if score_min is not None:
            stmt = stmt.where(SignalDecision.ai_score >= score_min)
        if score_max is not None:
            stmt = stmt.where(SignalDecision.ai_score <= score_max)
        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    SignalDecision.token_symbol.ilike(like),
                    SignalDecision.token_address.ilike(like),
                )
            )
        if from_iso:
            stmt = stmt.where(SignalDecision.analyzed_at >= from_iso)
        if to_iso:
            stmt = stmt.where(SignalDecision.analyzed_at <= to_iso)
        return stmt

    async def list_paginated(
        self,
        *,
        actions: list[str] | None,
        risks: list[str] | None,
        score_min: float | None,
        score_max: float | None,
        q: str | None,
        from_iso: str | None,
        to_iso: str | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[SignalDecision], int]:
        base = select(SignalDecision)
        base = self._apply_filters(
            base,
            actions=actions, risks=risks,
            score_min=score_min, score_max=score_max,
            q=q, from_iso=from_iso, to_iso=to_iso,
        )

        count_stmt = self._apply_filters(
            select(func.count()).select_from(SignalDecision),
            actions=actions, risks=risks,
            score_min=score_min, score_max=score_max,
            q=q, from_iso=from_iso, to_iso=to_iso,
        )
        total = (await self.session.execute(count_stmt)).scalar_one()

        base = base.order_by(desc(SignalDecision.analyzed_at)).offset(offset).limit(limit)
        items = (await self.session.scalars(base)).all()
        return items, int(total)

    async def get_by_id(self, decision_id: uuid.UUID) -> SignalDecision | None:
        return await self.session.get(SignalDecision, decision_id)

    async def get_snapshot(self, decision_id: uuid.UUID) -> SignalTokenSnapshot | None:
        stmt = select(SignalTokenSnapshot).where(SignalTokenSnapshot.decision_id == decision_id)
        return await self.session.scalar(stmt)

    async def get_final_pnl(self, decision_id: uuid.UUID) -> float | None:
        """Если по сигналу была сделка и она закрыта — возвращает realized P&L."""
        from app.modules.trades.trades_models import TradePosition

        stmt = select(TradePosition).where(TradePosition.entry_signal_id == decision_id)
        position = await self.session.scalar(stmt)
        if not position:
            return None
        if position.status == "open":
            return None
        return float(position.realized_pnl_usd or 0)
