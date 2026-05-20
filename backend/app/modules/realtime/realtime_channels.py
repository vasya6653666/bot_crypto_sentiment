"""
Логические каналы realtime (для UI). Маппятся на Redis pub/sub каналы.
"""

from __future__ import annotations

from app.core.core_event_bus import CHANNELS

# Логическое имя ↔ Redis-канал.
# Логическое имя — то, на что подписывается фронт через WS.
LOGICAL_TO_REDIS: dict[str, str] = {
    "trades": CHANNELS.TRADES,
    "signals": CHANNELS.SIGNALS,
    "bot": CHANNELS.BOT,
    "logs": CHANNELS.LOGS,
    "config": CHANNELS.CONFIG,
}

REDIS_TO_LOGICAL: dict[str, str] = {v: k for k, v in LOGICAL_TO_REDIS.items()}


def map_logical(logical: str) -> str | None:
    return LOGICAL_TO_REDIS.get(logical)


def map_redis(channel: str) -> str | None:
    return REDIS_TO_LOGICAL.get(channel)
