from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from telethon import TelegramClient
from telethon.tl.types import Message

logger = logging.getLogger("sentiment_bot.telegram")

SOLANA_ADDRESS_RE = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
CASHTAG_RE = re.compile(r"\$([A-Z]{2,10})\b")


@dataclass
class TokenMention:
    token_symbol: str
    token_address: str
    channel: str
    message_text: str
    timestamp: datetime
    mention_count: int = 1


@dataclass
class MentionAggregator:
    mentions: dict[str, list[TokenMention]] = field(default_factory=dict)

    def add(self, mention: TokenMention) -> None:
        key = mention.token_address or mention.token_symbol
        if key not in self.mentions:
            self.mentions[key] = []
        self.mentions[key].append(mention)

    def get_hot_tokens(self, min_mentions: int = 2) -> list[tuple[str, list[TokenMention]]]:
        hot = [
            (key, mentions)
            for key, mentions in self.mentions.items()
            if len(mentions) >= min_mentions
        ]
        hot.sort(key=lambda x: len(x[1]), reverse=True)
        return hot

    def clear(self) -> None:
        self.mentions.clear()


class TelegramScraper:
    def __init__(
        self,
        api_id: int,
        api_hash: str,
        channels: list[str],
        session_name: str = "sentiment_bot",
    ) -> None:
        self.api_id = api_id
        self.api_hash = api_hash
        self.channels = channels
        self.session_name = session_name
        self._client: TelegramClient | None = None
        self.aggregator = MentionAggregator()

    async def start(self) -> None:
        self._client = TelegramClient(self.session_name, self.api_id, self.api_hash)
        await self._client.start()
        logger.info("Telegram client started")

    async def stop(self) -> None:
        if self._client:
            await self._client.disconnect()
            logger.info("Telegram client disconnected")

    async def scan_channels(self, limit_per_channel: int = 50) -> list[TokenMention]:
        if not self._client:
            raise RuntimeError("Telegram client not started. Call start() first.")

        self.aggregator.clear()
        all_mentions: list[TokenMention] = []

        for channel_name in self.channels:
            try:
                mentions = await self._scan_single_channel(channel_name, limit_per_channel)
                all_mentions.extend(mentions)
                logger.info("Channel @%s: found %d mentions", channel_name, len(mentions))
            except Exception as exc:
                logger.warning("Failed to scan @%s: %s", channel_name, exc)
                continue

        for m in all_mentions:
            self.aggregator.add(m)

        logger.info("Total mentions collected: %d", len(all_mentions))
        return all_mentions

    async def _scan_single_channel(
        self, channel_name: str, limit: int
    ) -> list[TokenMention]:
        if not self._client:
            return []

        mentions: list[TokenMention] = []
        async for message in self._client.iter_messages(channel_name, limit=limit):
            if not isinstance(message, Message) or not message.text:
                continue
            extracted = self._extract_mentions(message.text, channel_name, message.date)
            mentions.extend(extracted)

        return mentions

    def _extract_mentions(
        self, text: str, channel: str, timestamp: datetime | None
    ) -> list[TokenMention]:
        ts = timestamp or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        mentions: list[TokenMention] = []

        addresses = SOLANA_ADDRESS_RE.findall(text)
        for addr in addresses:
            mentions.append(
                TokenMention(
                    token_symbol="",
                    token_address=addr,
                    channel=channel,
                    message_text=text[:500],
                    timestamp=ts,
                )
            )

        cashtags = CASHTAG_RE.findall(text)
        for tag in cashtags:
            if tag in ("SOL", "BTC", "ETH", "USDT", "USDC"):
                continue
            mentions.append(
                TokenMention(
                    token_symbol=tag,
                    token_address="",
                    channel=channel,
                    message_text=text[:500],
                    timestamp=ts,
                )
            )

        return mentions
