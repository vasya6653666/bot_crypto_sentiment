"""
Бизнес-логика домена subscribers: список, пометка/удаление, рассылка.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.integration_telegram_api import TelegramApi
from app.modules.subscribers.subscribers_exceptions import (
    BroadcastEmptyAudienceError,
    SubscriberNotFoundError,
    TelegramNotConfiguredError,
)
from app.modules.subscribers.subscribers_models import (
    BroadcastMessage,
    TelegramSubscriber,
)
from app.modules.subscribers.subscribers_repository import SubscribersRepository
from app.modules.subscribers.subscribers_schemas import (
    BroadcastDeliveryDto,
    BroadcastDetailDto,
    BroadcastDto,
    SubscriberDto,
    SubscriberPatchRequest,
    SubscribersStatsDto,
)
from app.shared.shared_enums import BroadcastStatus

# Лимит Bot API: ~30 msg/sec. Берём 25 с запасом.
_BROADCAST_RATE = 25


class SubscribersService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SubscribersRepository(session)

    # ───────────── Подписчики ─────────────

    async def list_paginated(
        self,
        *,
        q: str | None,
        only_active: bool,
        offset: int,
        limit: int,
    ) -> tuple[list[SubscriberDto], int]:
        items, total = await self.repo.list_paginated(
            q=q, only_active=only_active, offset=offset, limit=limit
        )
        return [self._to_dto(s) for s in items], total

    async def patch(
        self, chat_id: int, payload: SubscriberPatchRequest
    ) -> SubscriberDto:
        sub = await self.repo.get_by_chat_id(chat_id)
        if not sub:
            raise SubscriberNotFoundError()

        if payload.notifications_enabled is not None:
            sub.notifications_enabled = payload.notifications_enabled
        if payload.is_admin is not None:
            sub.is_admin = payload.is_admin

        await self.session.commit()
        return self._to_dto(sub)

    async def delete(self, chat_id: int) -> None:
        affected = await self.repo.delete_by_chat_id(chat_id)
        if not affected:
            raise SubscriberNotFoundError()
        await self.session.commit()

    async def stats(self) -> SubscribersStatsDto:
        now = datetime.now(tz=timezone.utc)
        data = await self.repo.stats(
            since_24h=now - timedelta(hours=24),
            since_7d=now - timedelta(days=7),
        )
        return SubscribersStatsDto(**data)

    # ───────────── Рассылка ─────────────

    async def broadcast(
        self,
        *,
        text: str,
        only_admins: bool,
        created_by_user_id: uuid.UUID | None,
    ) -> BroadcastDto:
        api = TelegramApi()
        if not api.configured:
            raise TelegramNotConfiguredError()

        recipients = await self.repo.list_for_broadcast(only_admins=only_admins)
        if not recipients:
            raise BroadcastEmptyAudienceError()

        broadcast = await self.repo.create_broadcast(
            text=text,
            recipients_total=len(recipients),
            created_by_user_id=created_by_user_id,
        )
        broadcast.status = BroadcastStatus.SENDING.value
        broadcast.started_at = datetime.now(tz=timezone.utc)
        await self.session.commit()

        # Отправляем строго последовательно, но с rate-limit'ом.
        # 25/сек — простая защёлка через asyncio.sleep между батчами.
        delivered = 0
        failed = 0
        await self._dispatch_messages(
            api=api,
            broadcast_id=broadcast.id,
            recipients=recipients,
            text=text,
            on_result=self._make_result_handler(),
        )

        # пересчитываем по фактическим записям delivery
        items = await self.repo.list_deliveries(broadcast.id)
        delivered = sum(1 for i in items if i.delivered)
        failed = sum(1 for i in items if not i.delivered)

        broadcast.recipients_delivered = delivered
        broadcast.recipients_failed = failed
        broadcast.finished_at = datetime.now(tz=timezone.utc)
        if failed == 0:
            broadcast.status = BroadcastStatus.DONE.value
        elif delivered == 0:
            broadcast.status = BroadcastStatus.FAILED.value
        else:
            broadcast.status = BroadcastStatus.PARTIAL_FAILURE.value
        await self.session.commit()

        return self._broadcast_to_dto(broadcast)

    async def get_broadcast(self, broadcast_id: uuid.UUID) -> BroadcastDetailDto:
        broadcast = await self.repo.get_broadcast(broadcast_id)
        if not broadcast:
            raise SubscriberNotFoundError(message="Рассылка не найдена")
        deliveries = await self.repo.list_deliveries(broadcast_id)
        return BroadcastDetailDto(
            **self._broadcast_to_dto(broadcast).model_dump(by_alias=False),
            deliveries=[
                BroadcastDeliveryDto(
                    chat_id=d.chat_id,
                    delivered=d.delivered,
                    error_code=d.error_code,
                    error_message=d.error_message,
                    created_at=d.created_at,
                )
                for d in deliveries
            ],
        )

    # ───────────── Helpers ─────────────

    async def _dispatch_messages(
        self,
        *,
        api: TelegramApi,
        broadcast_id: uuid.UUID,
        recipients: Sequence[TelegramSubscriber],
        text: str,
        on_result,
    ) -> None:
        """
        Шлём сообщения с rate-limit'ом 25/сек: пакетами по 25, между пакетами sleep(1).
        Каждый delivery записывается отдельной транзакцией через session.commit() в repo.
        """
        import asyncio

        batch_size = _BROADCAST_RATE
        for start in range(0, len(recipients), batch_size):
            batch = recipients[start: start + batch_size]
            tasks = [
                self._send_one(
                    api=api, broadcast_id=broadcast_id, sub=sub, text=text, on_result=on_result
                )
                for sub in batch
            ]
            await asyncio.gather(*tasks, return_exceptions=True)
            # выдерживаем секунду между «волнами»
            if start + batch_size < len(recipients):
                await asyncio.sleep(1.0)

    @staticmethod
    def _make_result_handler():
        # Возвращаем замыкание-обёртку, чтобы service мог что-нибудь делать с каждым ответом.
        # Сейчас просто no-op, оставлено как точка расширения.
        async def _h(_chat_id: int, _ok: bool):
            return None
        return _h

    async def _send_one(
        self,
        *,
        api: TelegramApi,
        broadcast_id: uuid.UUID,
        sub: TelegramSubscriber,
        text: str,
        on_result,
    ) -> None:
        result = await api.send_message(chat_id=sub.chat_id, text=text)
        # Если пользователь нас заблокировал — обновляем подписчика
        if not result.ok and (result.error_code in {"403", "Forbidden"}
                              or "blocked" in (result.error_message or "").lower()):
            sub.is_blocked_by_user = True

        await self.repo.add_delivery(
            broadcast_id=broadcast_id,
            chat_id=sub.chat_id,
            delivered=result.ok,
            error_code=result.error_code,
            error_message=result.error_message,
        )
        # коммит каждые ~25 сообщений: пакет уже здесь, так что на каждом сообщении не страшно
        await self.session.commit()
        await on_result(sub.chat_id, result.ok)

    @staticmethod
    def _to_dto(s: TelegramSubscriber) -> SubscriberDto:
        return SubscriberDto(
            chat_id=s.chat_id,
            username=s.username,
            first_name=s.first_name,
            last_name=s.last_name,
            language_code=s.language_code,
            is_admin=s.is_admin,
            is_blocked_by_user=s.is_blocked_by_user,
            notifications_enabled=s.notifications_enabled,
            subscribed_at=s.subscribed_at,
            last_message_at=s.last_message_at,
            last_seen_at=s.last_seen_at,
        )

    @staticmethod
    def _broadcast_to_dto(b: BroadcastMessage) -> BroadcastDto:
        return BroadcastDto(
            id=b.id,
            text=b.text,
            status=b.status,
            recipients_total=b.recipients_total,
            recipients_delivered=b.recipients_delivered,
            recipients_failed=b.recipients_failed,
            started_at=b.started_at,
            finished_at=b.finished_at,
            created_at=b.created_at,
        )
