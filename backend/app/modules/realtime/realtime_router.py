"""
WebSocket-эндпоинт /api/v1/ws.

Авторизация через query-параметр `?access_token=...` (нельзя поставить
заголовок Authorization для нативного WS из браузера). Внутри проверяем
JWT теми же средствами, что и REST.

Протокол:
    Клиент шлёт {"op": "subscribe", "channels": [...]}, чтобы выбрать каналы.
    Сервер пушит {"channel", "type", "payload", "ts"} по входящим событиям.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.core_logging import get_logger
from app.core.core_security import decode_jwt
from app.modules.realtime.realtime_manager import realtime_manager
from app.modules.realtime.realtime_schemas import WsClientCommand

router = APIRouter(tags=["realtime"])
log = get_logger("realtime.ws")


@router.websocket("/ws")
async def websocket_endpoint(
    ws: WebSocket,
    access_token: str | None = Query(default=None, alias="access_token"),
) -> None:
    if not _verify_token(access_token):
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    conn = await realtime_manager.connect(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                await conn.send_json({"type": "error", "message": "invalid_json"})
                continue
            try:
                cmd = WsClientCommand.model_validate(payload)
            except Exception:  # noqa: BLE001
                await conn.send_json({"type": "error", "message": "invalid_command"})
                continue

            if cmd.op == "ping":
                await conn.send_json({"type": "pong"})
                continue
            if cmd.op == "subscribe":
                accepted = realtime_manager.subscribe(conn, cmd.channels)
                await conn.send_json({"type": "ack", "channels": accepted})
                continue
            if cmd.op == "unsubscribe":
                removed = realtime_manager.unsubscribe(conn, cmd.channels)
                await conn.send_json({"type": "ack", "channels": removed})
                continue
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001
        log.error("ws_loop_error", error=str(exc))
    finally:
        realtime_manager.disconnect(conn)


def _verify_token(token: str | None) -> bool:
    if not token:
        return False
    try:
        payload = decode_jwt(token)
    except Exception:
        return False
    return payload.get("type") == "access" and payload.get("sub") is not None
