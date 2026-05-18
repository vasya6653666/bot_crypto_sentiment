from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

logger = logging.getLogger("sentiment_bot.pumpfun")

PUMPFUN_API = "https://frontend-api-v3.pump.fun"


@dataclass
class PumpfunToken:
    address: str
    name: str
    symbol: str
    market_cap_usd: float
    volume_usd: float
    created_at: str
    reply_count: int
    description: str
    image_url: str
    creator: str
    is_nsfw: bool

    @property
    def age_hours(self) -> float:
        try:
            ts = datetime.fromisoformat(
                self.created_at.replace("Z", "+00:00")
            )
            delta = datetime.now(timezone.utc) - ts
            return delta.total_seconds() / 3600
        except (ValueError, TypeError):
            return 999.0


class PumpfunScraper:
    def __init__(
        self,
        min_market_cap: float = 5000.0,
        max_age_hours: int = 48,
        limit: int = 50,
    ) -> None:
        self.min_market_cap = min_market_cap
        self.max_age_hours = max_age_hours
        self.limit = limit
        self._client = httpx.AsyncClient(
            base_url=PUMPFUN_API,
            timeout=20.0,
            headers={"Accept": "application/json"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_trending_coins(self) -> list[PumpfunToken]:
        try:
            resp = await self._client.get(
                "/coins/trending",
                params={"limit": self.limit, "offset": 0},
            )
            resp.raise_for_status()
            return self._parse_and_filter(resp.json())
        except httpx.HTTPError as exc:
            logger.warning("Pump.fun trending fetch failed: %s", exc)
            return []

    async def get_latest_coins(self) -> list[PumpfunToken]:
        try:
            resp = await self._client.get(
                "/coins/latest",
                params={"limit": self.limit, "offset": 0},
            )
            resp.raise_for_status()
            return self._parse_and_filter(resp.json())
        except httpx.HTTPError as exc:
            logger.warning("Pump.fun latest fetch failed: %s", exc)
            return []

    async def get_king_of_the_hill(self) -> list[PumpfunToken]:
        try:
            resp = await self._client.get(
                "/coins/king-of-the-hill",
                params={"limit": self.limit, "offset": 0},
            )
            resp.raise_for_status()
            return self._parse_and_filter(resp.json())
        except httpx.HTTPError as exc:
            logger.warning("Pump.fun king-of-the-hill fetch failed: %s", exc)
            return []

    def _parse_and_filter(self, raw: list[dict] | dict) -> list[PumpfunToken]:
        items = raw if isinstance(raw, list) else raw.get("coins", raw.get("data", []))
        if not isinstance(items, list):
            return []

        tokens: list[PumpfunToken] = []
        for item in items:
            try:
                token = PumpfunToken(
                    address=str(item.get("mint", "")),
                    name=str(item.get("name", "")),
                    symbol=str(item.get("symbol", "")),
                    market_cap_usd=float(item.get("usd_market_cap", 0)),
                    volume_usd=float(item.get("total_supply", 0)),
                    created_at=str(item.get("created_timestamp", "")),
                    reply_count=int(item.get("reply_count", 0)),
                    description=str(item.get("description", ""))[:300],
                    image_url=str(item.get("image_uri", "")),
                    creator=str(item.get("creator", "")),
                    is_nsfw=bool(item.get("is_nsfw", False)),
                )
                if not token.address:
                    continue
                if token.is_nsfw:
                    continue
                if token.market_cap_usd < self.min_market_cap:
                    continue
                if token.age_hours > self.max_age_hours:
                    continue
                tokens.append(token)
            except (KeyError, ValueError, TypeError) as exc:
                logger.debug("Skip malformed pump.fun entry: %s", exc)
                continue

        tokens.sort(key=lambda t: t.market_cap_usd, reverse=True)
        logger.info("Pump.fun: %d tokens after filtering", len(tokens))
        return tokens
