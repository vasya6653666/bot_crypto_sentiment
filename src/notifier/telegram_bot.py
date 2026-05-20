"""
Telegram-нотификатор: рассылка сигналов всем подписчикам.

Источник правды — таблица `subscribers_telegram` в Postgres.
`last_update_id` для long-polling — в Redis.

Старый `data/subscribers.json` остался как backup, при первом запуске
бот автоматически перенесёт оттуда подписчиков (метод `migrate_legacy_subscribers`).
"""

from __future__ import annotations

import html
import json
import logging
from pathlib import Path

import httpx

from src.utils.bot_data_access import get_bot_data_access

logger = logging.getLogger("sentiment_bot.notifier")

TG_API = "https://api.telegram.org"
LEGACY_SUBSCRIBERS_FILE = Path("data/subscribers.json")


class TelegramNotifier:
    def __init__(
        self,
        bot_token: str,
        chat_id: str = "",
        admin_chat_id: str = "",
    ) -> None:
        self.bot_token = bot_token
        self.fallback_chat_id = chat_id
        self.fallback_admin_chat_id = admin_chat_id
        self._http = httpx.AsyncClient(timeout=15.0)
        self._base = f"{TG_API}/bot{bot_token}"
        self._data = get_bot_data_access()

    async def close(self) -> None:
        await self._http.aclose()

    # ───────────── Подписчики ─────────────

    async def migrate_legacy_subscribers(self) -> None:
        """Переносит подписчиков из data/subscribers.json в БД (один раз)."""
        if not LEGACY_SUBSCRIBERS_FILE.exists():
            return
        try:
            data = json.loads(LEGACY_SUBSCRIBERS_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            return
        for raw in data.get("subscribers", []):
            try:
                cid = int(raw)
            except (TypeError, ValueError):
                continue
            await self._data.subscribers.add(cid)
        # last_update_id переносим в Redis
        try:
            last_id = int(data.get("last_update_id", 0))
            if last_id:
                await self._data.subscribers.set_last_update_id(last_id)
        except (TypeError, ValueError):
            pass
        logger.info("Legacy subscribers migrated from JSON")

    async def poll_new_subscribers(self) -> None:
        """Long-polling: ловим новые /start и /stop, обновляем БД."""
        try:
            params: dict = {"timeout": 0}
            last_id = await self._data.subscribers.get_last_update_id()
            if last_id:
                params["offset"] = last_id + 1

            resp = await self._http.get(f"{self._base}/getUpdates", params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("result", [])

            max_id = last_id
            for update in results:
                update_id = update.get("update_id", 0)
                if update_id > max_id:
                    max_id = update_id

                msg = update.get("message", {})
                text = (msg.get("text") or "").strip()
                chat = msg.get("chat", {})
                cid = chat.get("id")
                if not cid:
                    continue

                if text.startswith("/start"):
                    created = await self._data.subscribers.add(
                        int(cid),
                        username=chat.get("username"),
                        first_name=chat.get("first_name"),
                    )
                    if created:
                        logger.info("Новый подписчик: %s", cid)
                        await self._send_to_chat(
                            int(cid),
                            "⚡️ <b>Добро пожаловать в Crypto Sentiment Bot</b>\n\n"
                            "Ты подписан на AI-сигналы по мемкоинам Solana.\n\n"
                            "▸ Сигналы на вход в позицию\n"
                            "▸ Уведомления о закрытии (TP/SL)\n"
                            "▸ AI-анализ каждого токена\n\n"
                            "Сигналы приходят автоматически.\n"
                            "Отписаться — /stop",
                        )

                elif text.startswith("/stop"):
                    await self._data.subscribers.disable(int(cid))
                    logger.info("Подписчик отписался: %s", cid)
                    await self._send_to_chat(
                        int(cid),
                        "— Ты отписан. /start чтобы вернуться.",
                    )

            if max_id > last_id:
                await self._data.subscribers.set_last_update_id(max_id)

        except httpx.HTTPError as exc:
            logger.warning("Ошибка при получении обновлений Telegram: %s", exc)

    async def ensure_chat_id(self) -> bool:
        """Проверяем есть ли подписчики; пытаемся подтянуть новых."""
        # Если в конфиге был задан fallback_chat_id — добавим его как подписчика
        if self.fallback_chat_id:
            try:
                await self._data.subscribers.add(int(self.fallback_chat_id))
            except (TypeError, ValueError):
                pass
        await self.poll_new_subscribers()
        chats = await self._data.subscribers.list_chat_ids(only_enabled=True)
        if chats:
            return True
        logger.warning("Нет подписчиков. Отправьте /start боту в Telegram!")
        return False

    # ───────────── Отправка ─────────────

    async def notify_admin_error(self, error_text: str) -> None:
        admins = await self._data.subscribers.admin_chat_ids()
        if not admins and self.fallback_admin_chat_id:
            try:
                admins = [int(self.fallback_admin_chat_id)]
            except (TypeError, ValueError):
                admins = []
        if not admins:
            logger.debug("admin_chat_id не задан — ошибка не отправлена")
            return
        safe = html.escape(error_text[:500])
        msg = (
            f"⛔ <b>ОШИБКА БОТА</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"<code>{safe}</code>"
        )
        for cid in admins:
            await self._send_to_chat(cid, msg)

    async def _send_to_chat(self, chat_id: int, text: str, parse_mode: str = "HTML") -> bool:
        try:
            resp = await self._http.post(
                f"{self._base}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True,
                },
            )
            if resp.status_code == 403:
                await self._data.subscribers.mark_blocked(chat_id)
                return False
            resp.raise_for_status()
            return True
        except httpx.HTTPError as exc:
            logger.warning("Не удалось отправить сообщение в %s: %s", chat_id, exc)
            return False

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """Рассылка всем активным подписчикам."""
        await self.poll_new_subscribers()
        chats = await self._data.subscribers.list_chat_ids(only_enabled=True)
        if not chats:
            logger.warning("Нет подписчиков для рассылки")
            return False
        any_ok = False
        for cid in chats:
            if await self._send_to_chat(cid, text, parse_mode):
                any_ok = True
        return any_ok

    # ───────────── Форматирование (без изменений по содержанию) ─────────────

    def format_signal(
        self,
        symbol: str,
        address: str,
        price_usd: float,
        score: float,
        confidence: float,
        risk_level: str,
        scam_probability: float,
        reasoning: str,
        red_flags: list[str],
        green_flags: list[str],
        liquidity_usd: float = 0,
        volume_24h_usd: float = 0,
        price_change_1h: float = 0,
        source: str = "",
        weak: bool = False,
    ) -> str:
        risk_map = {
            "LOW": "◉ Низкий",
            "MEDIUM": "◉ Средний",
            "HIGH": "◉ Высокий",
            "EXTREME": "◉ Критический",
        }
        risk_text = risk_map.get(risk_level, "◉ Неизвестно")
        short_addr = f"{address[:6]}...{address[-4:]}"
        dexscreener_url = f"https://dexscreener.com/solana/{address}"
        safe_reasoning = html.escape(reasoning[:200])
        safe_symbol = html.escape(symbol)

        flags_text = ""
        if green_flags:
            safe_green = [html.escape(f) for f in green_flags[:3]]
            flags_text += "\n  ＋ " + "\n  ＋ ".join(safe_green)
        if red_flags:
            safe_red = [html.escape(f) for f in red_flags[:3]]
            flags_text += "\n  － " + "\n  － ".join(safe_red)

        if weak:
            header = f"⊙ <b>AI ВИДИТ ПОТЕНЦИАЛ │ ${safe_symbol}</b>"
            note = "\n<i>Информационный сигнал — наши доп. фильтры не пропустили этот токен в торговлю.</i>\n"
        else:
            header = f"⚡️ <b>СИГНАЛ │ ${safe_symbol}</b>"
            note = ""

        return (
            f"{header}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{note}"
            f"\n"
            f"▸ Цена: <code>${price_usd:.10f}</code>\n"
            f"▸ AI-скор: <b>{score:.2f}</b> / 1.0\n"
            f"▸ Уверенность: {confidence:.0%}\n"
            f"▸ Риск: {risk_text}\n"
            f"▸ Скам: {scam_probability:.0%}\n"
            f"\n"
            f"┌ Ликвидность: ${liquidity_usd:,.0f}\n"
            f"│ Объём 24ч: ${volume_24h_usd:,.0f}\n"
            f"└ Δ 1ч: {price_change_1h:+.1f}%\n"
            f"{flags_text}\n"
            f"\n"
            f"<i>{safe_reasoning}</i>\n"
            f"\n"
            f"→ <a href=\"{dexscreener_url}\">{short_addr}</a>"
            f"{f' │ {html.escape(source)}' if source else ''}\n"
            f"<code>{address}</code>"
        )

    def format_sell_signal(
        self,
        symbol: str,
        reason: str,
        entry_price: float,
        exit_price: float,
        pnl_usd: float,
        pnl_pct: float,
    ) -> str:
        if pnl_usd >= 0:
            header = "▲ ТЕЙК-ПРОФИТ"
        else:
            header = "▼ СТОП-ЛОСС"
        safe_symbol = html.escape(symbol)
        return (
            f"{'＋' if pnl_usd >= 0 else '－'} <b>{header} │ ${safe_symbol}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"▸ Вход: <code>${entry_price:.10f}</code>\n"
            f"▸ Выход: <code>${exit_price:.10f}</code>\n"
            f"▸ P&L: <b>${pnl_usd:+.4f}</b> ({pnl_pct:+.1f}%)\n"
            f"▸ Причина: <code>{html.escape(reason)}</code>\n"
        )

    def format_startup(
        self,
        dry_run: bool,
        sources: list[str],
        budget: float,
        open_positions: int,
    ) -> str:
        mode = "DRY RUN (только сигналы)" if dry_run else "LIVE (реальная торговля)"
        return (
            f"⚡️ <b>Бот запущен</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"▸ Режим: {mode}\n"
            f"▸ Источники: {', '.join(sources)}\n"
            f"▸ Бюджет: ${budget:.0f}\n"
            f"▸ Позиции: {open_positions}\n"
        )
