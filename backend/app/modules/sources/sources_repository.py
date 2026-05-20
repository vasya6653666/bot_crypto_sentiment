"""
Доступ к таблицам sources_health_pings и sources_usage_stats.

Бизнес-логика и агрегации — в sources_service.py.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sources.sources_models import SourceHealthPing, SourceUsageStat


class SourcesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ───────────── Пинги ─────────────

    async def add_ping(
        self,
        *,
        source_name: str,
        is_ok: bool,
        latency_ms: int | None,
        status_code: int | None,
        error_message: str | None,
    ) -> SourceHealthPing:
        ping = SourceHealthPing(
            source_name=source_name,
            is_ok=is_ok,
            latency_ms=latency_ms,
            status_code=status_code,
            error_message=error_message,
        )
        self.session.add(ping)
        await self.session.flush()
        return ping

    async def get_last_ping(self, source_name: str) -> SourceHealthPing | None:
        stmt = (
            select(SourceHealthPing)
            .where(SourceHealthPing.source_name == source_name)
            .order_by(desc(SourceHealthPing.created_at))
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def get_last_ok_ping(self, source_name: str) -> SourceHealthPing | None:
        stmt = (
            select(SourceHealthPing)
            .where(SourceHealthPing.source_name == source_name)
            .where(SourceHealthPing.is_ok.is_(True))
            .order_by(desc(SourceHealthPing.created_at))
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def get_last_error_ping(self, source_name: str) -> SourceHealthPing | None:
        stmt = (
            select(SourceHealthPing)
            .where(SourceHealthPing.source_name == source_name)
            .where(SourceHealthPing.is_ok.is_(False))
            .order_by(desc(SourceHealthPing.created_at))
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def list_pings(
        self,
        source_name: str,
        *,
        since: datetime | None = None,
        limit: int = 200,
    ) -> Sequence[SourceHealthPing]:
        stmt = select(SourceHealthPing).where(SourceHealthPing.source_name == source_name)
        if since:
            stmt = stmt.where(SourceHealthPing.created_at >= since)
        stmt = stmt.order_by(desc(SourceHealthPing.created_at)).limit(limit)
        return (await self.session.scalars(stmt)).all()

    async def count_pings_window(
        self,
        source_name: str,
        *,
        since: datetime,
    ) -> tuple[int, int]:
        """Возвращает (total, failed) за период начиная с `since`."""
        total_stmt = (
            select(func.count())
            .select_from(SourceHealthPing)
            .where(SourceHealthPing.source_name == source_name)
            .where(SourceHealthPing.created_at >= since)
        )
        failed_stmt = total_stmt.where(SourceHealthPing.is_ok.is_(False))

        total = (await self.session.execute(total_stmt)).scalar_one()
        failed = (await self.session.execute(failed_stmt)).scalar_one()
        return int(total or 0), int(failed or 0)

    # ───────────── Дневные агрегаты ─────────────

    async def list_usage(
        self,
        source_name: str,
        *,
        days: int = 7,
    ) -> Sequence[SourceUsageStat]:
        cutoff = (datetime.now(tz=timezone.utc) - timedelta(days=days)).date()
        stmt = (
            select(SourceUsageStat)
            .where(SourceUsageStat.source_name == source_name)
            .where(SourceUsageStat.day >= cutoff)
            .order_by(SourceUsageStat.day.asc())
        )
        return (await self.session.scalars(stmt)).all()

    async def upsert_usage(
        self,
        *,
        source_name: str,
        day: date,
        delta_total: int = 0,
        delta_failed: int = 0,
        delta_tokens: int = 0,
        delta_cost_usd: float = 0.0,
    ) -> SourceUsageStat:
        """
        Идемпотентное добавление в дневной счётчик.
        Используется ботом при каждом запросе к источнику.
        """
        stmt = (
            select(SourceUsageStat)
            .where(SourceUsageStat.source_name == source_name)
            .where(SourceUsageStat.day == day)
        )
        existing = await self.session.scalar(stmt)
        if existing:
            existing.requests_total += delta_total
            existing.requests_failed += delta_failed
            if delta_tokens:
                existing.tokens_consumed = (existing.tokens_consumed or 0) + delta_tokens
            if delta_cost_usd:
                from decimal import Decimal as _D
                existing.cost_usd = (existing.cost_usd or _D(0)) + _D(str(delta_cost_usd))
            await self.session.flush()
            return existing

        from decimal import Decimal as _D
        row = SourceUsageStat(
            source_name=source_name,
            day=day,
            requests_total=delta_total,
            requests_failed=delta_failed,
            tokens_consumed=delta_tokens or None,
            cost_usd=_D(str(delta_cost_usd)) if delta_cost_usd else None,
        )
        self.session.add(row)
        await self.session.flush()
        return row
