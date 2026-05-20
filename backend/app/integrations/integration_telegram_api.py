"""
Минималистичная обёртка над Telegram Bot API для серверной рассылки.

Используется доменом subscribers (рассылка) и settings (тестовое сообщение).

Токен бота читаем из config.yaml (`notifier.bot_token`). Хардкодов нет.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx
import yaml

from app.settings_app import get_settings


@dataclass(slots=True)
class SendResult:
    ok: bool
    error_code: str | None = None
    error_message: str | None = None


class TelegramApi:
    """Тонкий клиент к https://api.telegram.org."""

    def __init__(self, *, bot_token: str | None = None) -> None:
        self._token = bot_token or _read_bot_token()
        self._timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)

    @property
    def configured(self) -> bool:
        return bool(self._token)

    async def send_message(
        self,
        *,
        chat_id: int,
        text: str,
        parse_mode: str | None = "HTML",
        disable_web_page_preview: bool = True,
    ) -> SendResult:
        if not self._token:
            return SendResult(False, "no_token", "Bot token не настроен")

        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                r = await client.post(url, json=payload)
        except httpx.RequestError as exc:
            return SendResult(False, "network", str(exc)[:240])

        if r.status_code == 200:
            return SendResult(True)
        # Telegram возвращает {"ok": false, "error_code": ..., "description": "..."}
        try:
            body = r.json()
            return SendResult(
                False,
                str(body.get("error_code") or r.status_code),
                str(body.get("description") or r.text)[:240],
            )
        except Exception:
            return SendResult(False, str(r.status_code), r.text[:240])

    async def get_me(self) -> dict:
        """Удобно для проверки токена."""
        if not self._token:
            return {"ok": False, "description": "no_token"}
        url = f"https://api.telegram.org/bot{self._token}/getMe"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.get(url)
        try:
            return r.json()
        except Exception:
            return {"ok": False, "description": r.text[:240]}


def _read_bot_token() -> str | None:
    """Ищем bot_token в config.yaml бота. Без падений."""
    try:
        path = get_settings().bot_config_yaml
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    except Exception:
        return None
    notifier = cfg.get("notifier") or {}
    return notifier.get("bot_token") or None


# Простейший rate-limit для рассылки: 25 msg/sec — потолок Bot API ~30/sec.
async def throttled_dispatch(coros, *, rate_per_second: int = 25):
    """
    Выполняет переданные coroutines с ограничением `rate_per_second`.
    Возвращает список результатов в исходном порядке.
    """
    sem = asyncio.Semaphore(rate_per_second)

    async def runner(coro):
        async with sem:
            try:
                return await coro
            finally:
                # удерживаем слот ровно 1 секунду / rate_per_second
                await asyncio.sleep(1.0 / max(rate_per_second, 1))

    return await asyncio.gather(*(runner(c) for c in coros), return_exceptions=True)
