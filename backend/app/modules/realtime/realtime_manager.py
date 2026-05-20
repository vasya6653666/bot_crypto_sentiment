"""
Управление WS-подключениями.

Один экземпляр на процесс. Хранит активные подключения и подписки на каналы.
Слушает Redis pub/sub в одной фоновой задаче и раскладывает сообщения по
WebSocket'ам, чтобы не открывать pubsub на каждое соединение.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Iterable

from fastapi import WebSocket

from app.core.core_event_bus import CHANNELS, EventBus
from app.core.core_logging import get_logger
from app.modules.realtime.realtime_channels import LOGICAL_TO_REDIS, map_redis

log = get_logger("realtime")


class _Connection:
    __slots__ = ("ws", "channels", "lock")

    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws
        self.channels: set[str] = set()
        self.lock = asyncio.Lock()

    async def send_json(self, data: dict) -> None:
        async with self.lock:
            await self.ws.send_text(json.dumps(data, default=str))


class RealtimeManager:
    def __init__(self) -> None:
        self._connections: set[_Connection] = set()
        self._listener_task: asyncio.Task | None = None
        self._stopped = False

    # ───────────── Жизненный цикл ─────────────

    async def start(self) -> None:
        if self._listener_task is None:
            self._stopped = False
            self._listener_task = asyncio.create_task(self._listen_redis())

    async def stop(self) -> None:
        self._stopped = True
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except (asyncio.CancelledError, Exception):
                pass
            self._listener_task = None

    # ───────────── Подключения ─────────────

    async def connect(self, ws: WebSocket) -> _Connection:
        await self.start()
        await ws.accept()
        conn = _Connection(ws)
        self._connections.add(conn)
        await conn.send_json({"type": "ready", "ts": _now_iso()})
        return conn

    def disconnect(self, conn: _Connection) -> None:
        self._connections.discard(conn)

    def subscribe(self, conn: _Connection, channels: Iterable[str]) -> list[str]:
        accepted = [c for c in channels if c in LOGICAL_TO_REDIS]
        conn.channels.update(accepted)
        return accepted

    def unsubscribe(self, conn: _Connection, channels: Iterable[str]) -> list[str]:
        for c in channels:
            conn.channels.discard(c)
        return list(channels)

    # ───────────── Внутреннее: слушаем Redis ─────────────

    async def _listen_redis(self) -> None:
        bus = EventBus()
        channels = list(LOGICAL_TO_REDIS.values())
        try:
            async for event in bus.subscribe(*channels):
                if self._stopped:
                    break
                logical = map_redis(event.get("channel") or "")
                if not logical:
                    continue
                envelope = {
                    "channel": logical,
                    "type": event.get("type") or "event",
                    "payload": event.get("payload") or {},
                    "ts": _now_iso(),
                }
                await self._broadcast(logical, envelope)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.error("realtime_listener_failed", error=str(exc))

    async def _broadcast(self, logical_channel: str, envelope: dict) -> None:
        if not self._connections:
            return
        targets = [c for c in list(self._connections) if logical_channel in c.channels]
        if not targets:
            return

        async def _safe_send(conn: _Connection):
            try:
                await conn.send_json(envelope)
            except Exception:
                # клиент отвалился — выкинем при следующем receive
                self._connections.discard(conn)

        await asyncio.gather(*(_safe_send(c) for c in targets), return_exceptions=True)


def _now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


# Один экземпляр на процесс.
realtime_manager = RealtimeManager()
