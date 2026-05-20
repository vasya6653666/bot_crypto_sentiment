"""
Схемы домена subscribers (Telegram-подписчики и рассылки).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import BroadcastStatus


# ───────────── Подписчик ─────────────

class SubscriberDto(SharedBaseSchema):
    chat_id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    language_code: str | None = None

    is_admin: bool
    is_blocked_by_user: bool
    notifications_enabled: bool

    subscribed_at: datetime
    last_message_at: datetime | None = None
    last_seen_at: datetime | None = None


class SubscriberPatchRequest(SharedBaseSchema):
    """Частичное обновление подписчика."""
    notifications_enabled: bool | None = None
    is_admin: bool | None = None


# ───────────── Рассылки ─────────────

class BroadcastRequest(SharedBaseSchema):
    text: str = Field(min_length=1, max_length=4096)
    """Тело сообщения. До 4096 символов — лимит Telegram."""
    only_admins: bool = False


class BroadcastDto(SharedBaseSchema):
    id: UUID
    text: str
    status: BroadcastStatus
    recipients_total: int
    recipients_delivered: int
    recipients_failed: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime


class BroadcastDeliveryDto(SharedBaseSchema):
    chat_id: int
    delivered: bool
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime


class BroadcastDetailDto(BroadcastDto):
    deliveries: list[BroadcastDeliveryDto]


# ───────────── Статистика ─────────────

class SubscribersStatsDto(SharedBaseSchema):
    total: int
    active: int
    """Notifications включены и не заблокированы пользователем."""
    blocked: int
    """is_blocked_by_user = true."""
    admins: int
    new_24h: int
    new_7d: int
