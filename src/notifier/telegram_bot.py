from __future__ import annotations

import html
import logging

import httpx

logger = logging.getLogger("sentiment_bot.notifier")

TG_API = "https://api.telegram.org"


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str = "") -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self._http = httpx.AsyncClient(timeout=15.0)
        self._base = f"{TG_API}/bot{bot_token}"

    async def close(self) -> None:
        await self._http.aclose()

    async def ensure_chat_id(self) -> bool:
        if self.chat_id:
            return True

        try:
            resp = await self._http.get(f"{self._base}/getUpdates")
            resp.raise_for_status()
            data = resp.json()
            results = data.get("result", [])
            for update in results:
                msg = update.get("message", {})
                chat = msg.get("chat", {})
                cid = chat.get("id")
                if cid:
                    self.chat_id = str(cid)
                    logger.info("Auto-detected Telegram chat_id: %s", self.chat_id)
                    return True
        except httpx.HTTPError as exc:
            logger.warning("Failed to get Telegram updates: %s", exc)

        logger.warning(
            "No chat_id configured and no messages found. "
            "Send /start to your Telegram bot first!"
        )
        return False

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        if not self.chat_id:
            ok = await self.ensure_chat_id()
            if not ok:
                return False

        try:
            resp = await self._http.post(
                f"{self._base}/sendMessage",
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True,
                },
            )
            resp.raise_for_status()
            return True
        except httpx.HTTPError as exc:
            logger.warning("Failed to send Telegram message: %s", exc)
            return False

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
    ) -> str:
        risk_emoji = {
            "LOW": "\U0001f7e2",
            "MEDIUM": "\U0001f7e1",
            "HIGH": "\U0001f7e0",
            "EXTREME": "\U0001f534",
        }.get(risk_level, "\u26aa")

        short_addr = f"{address[:6]}...{address[-4:]}"
        dexscreener_url = f"https://dexscreener.com/solana/{address}"
        safe_reasoning = html.escape(reasoning[:200])
        safe_symbol = html.escape(symbol)

        safe_green = [html.escape(f) for f in green_flags[:3]]
        safe_red = [html.escape(f) for f in red_flags[:3]]
        flags_text = ""
        if safe_green:
            flags_text += "\n\U0001f7e2 " + " | ".join(safe_green)
        if safe_red:
            flags_text += "\n\U0001f534 " + " | ".join(safe_red)

        return (
            f"\U0001f4e2 <b>SIGNAL: ${safe_symbol}</b>\n"
            f"\n"
            f"\U0001f4b0 Price: <code>${price_usd:.10f}</code>\n"
            f"\U0001f4ca Score: <b>{score:.2f}</b> / 1.0\n"
            f"\U0001f3af Confidence: {confidence:.0%}\n"
            f"{risk_emoji} Risk: {risk_level}\n"
            f"\U0001f6a8 Scam prob: {scam_probability:.0%}\n"
            f"\n"
            f"\U0001f4a7 Liquidity: ${liquidity_usd:,.0f}\n"
            f"\U0001f4c8 Volume 24h: ${volume_24h_usd:,.0f}\n"
            f"\U0001f4c9 Change 1h: {price_change_1h:+.1f}%\n"
            f"{flags_text}\n"
            f"\n"
            f"\U0001f4dd {safe_reasoning}\n"
            f"\n"
            f"\U0001f517 <a href=\"{dexscreener_url}\">{short_addr}</a>"
            f"{f' | Source: {html.escape(source)}' if source else ''}\n"
            f"\n"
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
        emoji = "\U0001f4b0" if pnl_usd >= 0 else "\U0001f4a9"
        action = "TAKE PROFIT" if "tp" in reason else "STOP LOSS"
        safe_symbol = html.escape(symbol)
        safe_reason = html.escape(reason)
        return (
            f"{emoji} <b>{action}: ${safe_symbol}</b>\n"
            f"\n"
            f"Entry: <code>${entry_price:.10f}</code>\n"
            f"Exit: <code>${exit_price:.10f}</code>\n"
            f"P&L: <b>${pnl_usd:+.4f}</b> ({pnl_pct:+.1f}%)\n"
            f"Reason: {safe_reason}"
        )

    def format_startup(
        self,
        dry_run: bool,
        sources: list[str],
        budget: float,
        open_positions: int,
    ) -> str:
        mode = "\U0001f7e1 DRY RUN (signals only)" if dry_run else "\U0001f7e2 LIVE TRADING"
        return (
            f"\U0001f680 <b>Sentiment Bot Started</b>\n"
            f"\n"
            f"Mode: {mode}\n"
            f"Sources: {', '.join(sources)}\n"
            f"Budget: ${budget:.0f}\n"
            f"Open positions: {open_positions}"
        )
