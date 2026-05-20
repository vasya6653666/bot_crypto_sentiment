"""
Схемы команд и сообщений realtime-WS.

Клиент → сервер:
    { "op": "subscribe",   "channels": ["trades", "signals"] }
    { "op": "unsubscribe", "channels": ["trades"] }
    { "op": "ping" }

Сервер → клиент:
    { "channel": "trades", "type": "opened", "payload": {...}, "ts": "..." }
    { "type": "ack",   "channels": ["trades"] }
    { "type": "error", "message": "..." }
    { "type": "pong" }
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class WsClientCommand(BaseModel):
    op: Literal["subscribe", "unsubscribe", "ping"]
    channels: list[str] = Field(default_factory=list)


class WsServerEnvelope(BaseModel):
    channel: str | None = None
    type: str
    payload: dict | None = None
    ts: str | None = None
