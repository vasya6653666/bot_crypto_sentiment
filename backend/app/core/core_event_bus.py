"""
Pub/sub-обёртка над Redis. Используется для realtime-событий между ботом и API.

Каналы Redis:
    events:trades   — открытие / обновление / закрытие позиций
    events:signals  — новый AI-сигнал
    events:bot      — статус бота (running/stopped/error)
    events:logs     — поток логов (если нужен)
    events:config   — изменение настроек (бот слушает и hot-reload'ит)

API-сторона: подписывается на каналы и пушит в WebSocket-клиентов.
Сторона бота: только публикует.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

from redis.asyncio import Redis

from app.core.core_redis import get_redis


@dataclass(frozen=True)
class EventChannel:
    """Имена pub/sub-каналов в Redis."""
    TRADES: str = "events:trades"
    SIGNALS: str = "events:signals"
    BOT: str = "events:bot"
    LOGS: str = "events:logs"
    CONFIG: str = "events:config"


CHANNELS = EventChannel()


class EventBus:
    """Лёгкий wrapper над redis pub/sub: publish + subscribe."""

    def __init__(self, redis: Redis | None = None):
        self._redis = redis

    @property
    def redis(self) -> Redis:
        return self._redis or get_redis()

    async def publish(self, channel: str, event_type: str, payload: dict) -> None:
        """Опубликовать событие в Redis-канале. Тело — JSON."""
        envelope = {"type": event_type, "payload": payload}
        await self.redis.publish(channel, json.dumps(envelope, default=str))

    async def subscribe(self, *channels: str) -> AsyncIterator[dict]:
        """Подписка на каналы. Возвращает асинхронный итератор сообщений."""
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(*channels)
        try:
            async for raw in pubsub.listen():
                if raw["type"] != "message":
                    continue
                try:
                    body = json.loads(raw["data"])
                except (TypeError, ValueError):
                    continue
                yield {
                    "channel": raw["channel"],
                    "type": body.get("type"),
                    "payload": body.get("payload"),
                }
        finally:
            await pubsub.unsubscribe(*channels)
            await pubsub.aclose()


def get_event_bus() -> EventBus:
    return EventBus()
