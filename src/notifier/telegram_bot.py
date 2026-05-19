"""Telegram-нотификатор для рассылки сигналов всем подписчикам бота."""

from __future__ import annotations

import html
import json
import logging
from pathlib import Path

import httpx

logger = logging.getLogger("sentiment_bot.notifier")

TG_API = "https://api.telegram.org"

# Файл для хранения всех подписчиков
SUBSCRIBERS_FILE = Path("data/subscribers.json")


class TelegramNotifier:
    """Отправляет сигналы всем пользователям, которые написали /start боту."""

    def __init__(
        self, bot_token: str, chat_id: str = "", admin_chat_id: str = ""
    ) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.admin_chat_id = admin_chat_id
        self._http = httpx.AsyncClient(timeout=15.0)
        self._base = f"{TG_API}/bot{bot_token}"
        self._subscribers: set[str] = set()
        self._last_update_id: int = 0
        self._load_subscribers()

    def _load_subscribers(self) -> None:
        """Загружаем список подписчиков из файла."""
        if SUBSCRIBERS_FILE.exists():
            try:
                data = json.loads(SUBSCRIBERS_FILE.read_text())
                self._subscribers = set(data.get("subscribers", []))
                self._last_update_id = data.get("last_update_id", 0)
            except (json.JSONDecodeError, KeyError):
                self._subscribers = set()

        # Если указан chat_id в конфиге — добавляем его тоже
        if self.chat_id:
            self._subscribers.add(self.chat_id)

    def _save_subscribers(self) -> None:
        """Сохраняем список подписчиков в файл."""
        SUBSCRIBERS_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "subscribers": list(self._subscribers),
            "last_update_id": self._last_update_id,
        }
        SUBSCRIBERS_FILE.write_text(json.dumps(data, indent=2))

    async def close(self) -> None:
        await self._http.aclose()

    async def notify_admin_error(self, error_text: str) -> None:
        """Отправляет сообщение об ошибке лично админу."""
        if not self.admin_chat_id:
            logger.debug("admin_chat_id не задан — ошибка не отправлена")
            return
        safe_error = html.escape(error_text[:500])
        msg = (
            f"⛔ <b>ОШИБКА БОТА</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"\n"
            f"<code>{safe_error}</code>"
        )
        await self._send_to_chat(self.admin_chat_id, msg)

    async def poll_new_subscribers(self) -> None:
        """Проверяем новые /start сообщения и добавляем подписчиков."""
        try:
            params: dict = {"timeout": 0}
            if self._last_update_id:
                params["offset"] = self._last_update_id + 1

            resp = await self._http.get(f"{self._base}/getUpdates", params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("result", [])

            for update in results:
                update_id = update.get("update_id", 0)
                if update_id > self._last_update_id:
                    self._last_update_id = update_id

                msg = update.get("message", {})
                text = msg.get("text", "")
                chat = msg.get("chat", {})
                cid = str(chat.get("id", ""))

                if cid and text.strip().startswith("/start"):
                    if cid not in self._subscribers:
                        self._subscribers.add(cid)
                        logger.info("Новый подписчик: %s", cid)
                        # Приветственное сообщение новому подписчику
                        await self._send_to_chat(
                            cid,
                            "⚡️ <b>Добро пожаловать в Crypto Sentiment Bot</b>\n\n"
                            "Ты подписан на AI-сигналы по мемкоинам Solana.\n\n"
                            "▸ Сигналы на вход в позицию\n"
                            "▸ Уведомления о закрытии (TP/SL)\n"
                            "▸ AI-анализ каждого токена\n\n"
                            "Сигналы приходят автоматически.\n"
                            "Отписаться — /stop",
                        )

                elif cid and text.strip().startswith("/stop"):
                    if cid in self._subscribers:
                        self._subscribers.discard(cid)
                        logger.info("Подписчик отписался: %s", cid)
                        await self._send_to_chat(
                            cid,
                            "— Ты отписан. /start чтобы вернуться.",
                        )

            if results:
                self._save_subscribers()

        except httpx.HTTPError as exc:
            logger.warning("Ошибка при получении обновлений Telegram: %s", exc)

    async def ensure_chat_id(self) -> bool:
        """Проверяем наличие подписчиков, подтягиваем новых."""
        await self.poll_new_subscribers()
        if self._subscribers:
            return True

        logger.warning(
            "Нет подписчиков. Отправьте /start боту в Telegram!"
        )
        return False

    async def _send_to_chat(self, chat_id: str, text: str, parse_mode: str = "HTML") -> bool:
        """Отправка сообщения в конкретный чат."""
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
            resp.raise_for_status()
            return True
        except httpx.HTTPError as exc:
            logger.warning("Не удалось отправить сообщение в %s: %s", chat_id, exc)
            return False

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """Рассылка сообщения всем подписчикам."""
        await self.poll_new_subscribers()

        if not self._subscribers:
            logger.warning("Нет подписчиков для рассылки")
            return False

        success = False
        dead_subscribers: set[str] = set()

        for chat_id in self._subscribers:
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
                    dead_subscribers.add(chat_id)
                    logger.info("Подписчик %s заблокировал бота, удаляю", chat_id)
                else:
                    resp.raise_for_status()
                    success = True
            except httpx.HTTPError as exc:
                logger.warning("Ошибка отправки в %s: %s", chat_id, exc)

        if dead_subscribers:
            self._subscribers -= dead_subscribers
            self._save_subscribers()

        return success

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
        """Форматирование сигнала на покупку.
        weak=True — AI сказал BUY, но наши доп.фильтры отсекли (информационный сигнал)."""
        risk_map = {
            "LOW": ("◉ Низкий", "low"),
            "MEDIUM": ("◉ Средний", "med"),
            "HIGH": ("◉ Высокий", "high"),
            "EXTREME": ("◉ Критический", "ext"),
        }
        risk_text, _ = risk_map.get(risk_level, ("◉ Неизвестно", "?"))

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
        """Форматирование сигнала на продажу."""
        if pnl_usd >= 0:
            header = "▲ ТЕЙК-ПРОФИТ"
        else:
            header = "▼ СТОП-ЛОСС"

        safe_symbol = html.escape(symbol)

        return (
            f"{'＋' if pnl_usd >= 0 else '－'} <b>{header} │ ${safe_symbol}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"\n"
            f"▸ Вход: <code>${entry_price:.10f}</code>\n"
            f"▸ Выход: <code>${exit_price:.10f}</code>\n"
            f"▸ P&L: <b>${pnl_usd:+.4f}</b> ({pnl_pct:+.1f}%)\n"
        )

    def format_startup(
        self,
        dry_run: bool,
        sources: list[str],
        budget: float,
        open_positions: int,
    ) -> str:
        """Форматирование сообщения о запуске."""
        if dry_run:
            mode = "DRY RUN (только сигналы)"
        else:
            mode = "LIVE (реальная торговля)"

        return (
            f"⚡️ <b>Бот запущен</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"\n"
            f"▸ Режим: {mode}\n"
            f"▸ Источники: {', '.join(sources)}\n"
            f"▸ Бюджет: ${budget:.0f}\n"
            f"▸ Позиции: {open_positions}\n"
            f"▸ Подписчики: {len(self._subscribers)}"
        )
