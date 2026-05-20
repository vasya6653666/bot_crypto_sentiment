"""
Async-клиент Redis. Один на процесс. Используется для кеша и pub/sub.
"""

from __future__ import annotations

from redis.asyncio import Redis, from_url

from app.settings_app import get_settings

_client: Redis | None = None


def get_redis() -> Redis:
    """Singleton Redis-клиента. Ленивая инициализация."""
    global _client
    if _client is None:
        settings = get_settings()
        _client = from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
    return _client


async def dispose_redis() -> None:
    """Закрывает соединение. Вызывать в lifespan-shutdown."""
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None
