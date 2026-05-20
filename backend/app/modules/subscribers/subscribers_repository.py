"""
Доступ к таблицам subscribers_*.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Sequence

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.subscribers.subscribers_models import (
    BroadcastDelivery,
    BroadcastMessage,
    TelegramSubscriber,
)


class SubscribersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ───────────── Подписчики ─────────────

    async def list_paginated(
        self,
        *,
        q: str | None,
        only_active: bool,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[TelegramSubscriber], int]:
        base = select(TelegramSubscriber)
        if only_active:
            base = base.where(
                TelegramSubscriber.notifications_enabled.is_(True),
                TelegramSubscriber.is_blocked_by_user.is_(False),
            )
        if q:
            like = f"%{q}%"
            base = base.where(
                or_(
                    TelegramSubscriber.username.ilike(like),
                    TelegramSubscriber.first_name.ilike(like),
                    TelegramSubscriber.last_name.ilike(like),
                )
            )

        count_stmt = select(func.count()).select_from(base.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        items_stmt = base.order_by(desc(TelegramSubscriber.subscribed_at)).offset(offset).limit(limit)
        items = (await self.session.scalars(items_stmt)).all()
        return items, int(total)

    async def get_by_chat_id(self, chat_id: int) -> TelegramSubscriber | None:
        stmt = select(TelegramSubscriber).where(TelegramSubscriber.chat_id == chat_id)
        return await self.session.scalar(stmt)

    async def delete_by_chat_id(self, chat_id: int) -> int:
        sub = await self.get_by_chat_id(chat_id)
        if not sub:
            return 0
        await self.session.delete(sub)
        await self.session.flush()
        return 1

    async def list_for_broadcast(self, *, only_admins: bool) -> Sequence[TelegramSubscriber]:
        stmt = select(TelegramSubscriber).where(
            TelegramSubscriber.notifications_enabled.is_(True),
            TelegramSubscriber.is_blocked_by_user.is_(False),
        )
        if only_admins:
            stmt = stmt.where(TelegramSubscriber.is_admin.is_(True))
        return (await self.session.scalars(stmt)).all()

    async def stats(self, *, since_24h: datetime, since_7d: datetime) -> dict:
        async def _count(where=None) -> int:
            stmt = select(func.count()).select_from(TelegramSubscriber)
            if where is not None:
                stmt = stmt.where(where)
            return int((await self.session.execute(stmt)).scalar_one() or 0)

        return {
            "total": await _count(),
            "active": await _count(
                (TelegramSubscriber.notifications_enabled.is_(True))
                & (TelegramSubscriber.is_blocked_by_user.is_(False))
            ),
            "blocked": await _count(TelegramSubscriber.is_blocked_by_user.is_(True)),
            "admins": await _count(TelegramSubscriber.is_admin.is_(True)),
            "new_24h": await _count(TelegramSubscriber.subscribed_at >= since_24h),
            "new_7d": await _count(TelegramSubscriber.subscribed_at >= since_7d),
        }

    # ───────────── Рассылки ─────────────

    async def create_broadcast(
        self,
        *,
        text: str,
        recipients_total: int,
        created_by_user_id: uuid.UUID | None,
    ) -> BroadcastMessage:
        from app.shared.shared_enums import BroadcastStatus
        b = BroadcastMessage(
            text=text,
            recipients_total=recipients_total,
            recipients_delivered=0,
            recipients_failed=0,
            status=BroadcastStatus.QUEUED.value,
            created_by_user_id=created_by_user_id,
        )
        self.session.add(b)
        await self.session.flush()
        return b

    async def add_delivery(
        self,
        *,
        broadcast_id: uuid.UUID,
        chat_id: int,
        delivered: bool,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> BroadcastDelivery:
        d = BroadcastDelivery(
            broadcast_id=broadcast_id,
            chat_id=chat_id,
            delivered=delivered,
            error_code=error_code,
            error_message=error_message,
        )
        self.session.add(d)
        await self.session.flush()
        return d

    async def get_broadcast(self, broadcast_id: uuid.UUID) -> BroadcastMessage | None:
        return await self.session.get(BroadcastMessage, broadcast_id)

    async def list_deliveries(self, broadcast_id: uuid.UUID) -> Sequence[BroadcastDelivery]:
        stmt = (
            select(BroadcastDelivery)
            .where(BroadcastDelivery.broadcast_id == broadcast_id)
            .order_by(desc(BroadcastDelivery.created_at))
        )
        return (await self.session.scalars(stmt)).all()
