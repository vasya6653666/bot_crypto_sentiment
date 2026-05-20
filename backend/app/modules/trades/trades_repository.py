"""
Доступ к таблицам trades_positions и trades_events.

Никакой бизнес-логики — только запросы. Бизнес-логика в trades_service.py.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.trades.trades_models import TradeEvent, TradePosition
from app.shared.shared_base_repository import SharedBaseRepository
from app.shared.shared_enums import TradeStatus


class TradesRepository(SharedBaseRepository[TradePosition]):
    model = TradePosition

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    @staticmethod
    def _apply_filters(stmt, *, status: str | None, q: str | None):
        """Возвращает (stmt, count_stmt) с одинаковой WHERE-частью."""
        if status == "open":
            stmt = stmt.where(TradePosition.status == TradeStatus.OPEN.value)
        elif status == "closed":
            stmt = stmt.where(TradePosition.status != TradeStatus.OPEN.value)
        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    TradePosition.token_symbol.ilike(like),
                    TradePosition.token_address.ilike(like),
                )
            )
        return stmt

    async def list_paginated(
        self,
        *,
        status: str | None,
        q: str | None,
        sort: str | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[TradePosition], int]:
        """
        Возвращает (items, total). sort:
            "-opened_at" (default), "opened_at",
            "-pnl", "pnl",
        """
        base = select(TradePosition)
        base = self._apply_filters(base, status=status, q=q)

        # подсчёт total
        count_stmt = self._apply_filters(
            select(func.count()).select_from(TradePosition), status=status, q=q
        )
        total = (await self.session.execute(count_stmt)).scalar_one()

        # сортировка
        sort = (sort or "-opened_at").strip()
        if sort.lstrip("-") not in {"opened_at", "pnl"}:
            sort = "-opened_at"
        if sort == "opened_at":
            base = base.order_by(TradePosition.opened_at.asc())
        elif sort == "-opened_at":
            base = base.order_by(desc(TradePosition.opened_at))
        elif sort == "pnl":
            base = base.order_by(
                (TradePosition.realized_pnl_usd + TradePosition.unrealized_pnl_usd).asc()
            )
        elif sort == "-pnl":
            base = base.order_by(
                desc(TradePosition.realized_pnl_usd + TradePosition.unrealized_pnl_usd)
            )

        base = base.offset(offset).limit(limit)
        items = (await self.session.scalars(base)).all()
        return items, int(total)

    async def get_by_id(self, position_id: uuid.UUID) -> TradePosition | None:
        return await self.session.get(TradePosition, position_id)

    async def list_events(self, position_id: uuid.UUID) -> Sequence[TradeEvent]:
        stmt = (
            select(TradeEvent)
            .where(TradeEvent.position_id == position_id)
            .order_by(TradeEvent.created_at.asc())
        )
        return (await self.session.scalars(stmt)).all()
