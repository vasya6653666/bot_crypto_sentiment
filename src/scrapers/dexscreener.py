from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

logger = logging.getLogger("sentiment_bot.dexscreener")

BASE_URL = "https://api.dexscreener.com"


@dataclass
class TokenInfo:
    address: str
    symbol: str
    name: str
    price_usd: float
    liquidity_usd: float
    volume_24h_usd: float
    price_change_5m: float
    price_change_1h: float
    price_change_24h: float
    pair_created_at: datetime | None
    pair_address: str
    dex_id: str
    tx_count_24h: int
    buyers_24h: int
    sellers_24h: int

    @property
    def age_hours(self) -> float:
        if self.pair_created_at is None:
            return 9999.0
        delta = datetime.now(timezone.utc) - self.pair_created_at
        return delta.total_seconds() / 3600

    @property
    def buy_sell_ratio(self) -> float:
        if self.sellers_24h == 0:
            return float(self.buyers_24h) if self.buyers_24h > 0 else 0.0
        return self.buyers_24h / self.sellers_24h


class DexScreenerScraper:
    def __init__(
        self,
        chain: str = "solana",
        min_liquidity: float = 5000.0,
        min_volume: float = 10000.0,
        max_age_hours: int = 48,
    ) -> None:
        self.chain = chain
        self.min_liquidity = min_liquidity
        self.min_volume = min_volume
        self.max_age_hours = max_age_hours
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=30.0,
            headers={"User-Agent": "CryptoSentimentBot/0.1"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_trending_tokens(self) -> list[TokenInfo]:
        url = "/token-boosts/top/v1"
        resp = await self._client.get(url)
        resp.raise_for_status()
        data = resp.json()

        tokens: list[TokenInfo] = []
        for item in data:
            if item.get("chainId") != self.chain:
                continue
            token_address = item.get("tokenAddress", "")
            if token_address:
                detail = await self.get_token_info(token_address)
                if detail:
                    tokens.extend(detail)

        return self._filter_tokens(tokens)

    async def search_tokens(self, query: str) -> list[TokenInfo]:
        resp = await self._client.get("/latest/dex/search", params={"q": query})
        resp.raise_for_status()
        data = resp.json()
        return self._filter_tokens(self._parse_pairs(data.get("pairs", [])))

    async def get_token_info(self, token_address: str) -> list[TokenInfo]:
        resp = await self._client.get(f"/tokens/v1/{self.chain}/{token_address}")
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return self._filter_tokens(self._parse_pairs(data))
        return []

    async def get_new_pairs(self) -> list[TokenInfo]:
        resp = await self._client.get(f"/latest/dex/pairs/{self.chain}")
        resp.raise_for_status()
        data = resp.json()
        return self._filter_tokens(self._parse_pairs(data.get("pairs", [])))

    def _parse_pairs(self, pairs: list[dict]) -> list[TokenInfo]:
        tokens: list[TokenInfo] = []
        for pair in pairs:
            if pair.get("chainId") != self.chain:
                continue
            try:
                base_token = pair.get("baseToken", {})
                liquidity = pair.get("liquidity", {})
                volume = pair.get("volume", {})
                price_change = pair.get("priceChange", {})
                txns = pair.get("txns", {})
                txns_24h = txns.get("h24", {})

                created_at_ms = pair.get("pairCreatedAt")
                created_at = None
                if created_at_ms:
                    created_at = datetime.fromtimestamp(
                        created_at_ms / 1000, tz=timezone.utc
                    )

                token = TokenInfo(
                    address=base_token.get("address", ""),
                    symbol=base_token.get("symbol", ""),
                    name=base_token.get("name", ""),
                    price_usd=float(pair.get("priceUsd", 0) or 0),
                    liquidity_usd=float(liquidity.get("usd", 0) or 0),
                    volume_24h_usd=float(volume.get("h24", 0) or 0),
                    price_change_5m=float(price_change.get("m5", 0) or 0),
                    price_change_1h=float(price_change.get("h1", 0) or 0),
                    price_change_24h=float(price_change.get("h24", 0) or 0),
                    pair_created_at=created_at,
                    pair_address=pair.get("pairAddress", ""),
                    dex_id=pair.get("dexId", ""),
                    tx_count_24h=int(txns_24h.get("buys", 0)) + int(txns_24h.get("sells", 0)),
                    buyers_24h=int(txns_24h.get("buys", 0)),
                    sellers_24h=int(txns_24h.get("sells", 0)),
                )
                tokens.append(token)
            except (ValueError, TypeError, KeyError) as exc:
                logger.debug("Skipping malformed pair: %s", exc)
                continue
        return tokens

    def _filter_tokens(self, tokens: list[TokenInfo]) -> list[TokenInfo]:
        filtered: list[TokenInfo] = []
        seen_addresses: set[str] = set()
        for t in tokens:
            if t.address in seen_addresses:
                continue
            if t.liquidity_usd < self.min_liquidity:
                continue
            if t.volume_24h_usd < self.min_volume:
                continue
            if t.age_hours > self.max_age_hours:
                continue
            seen_addresses.add(t.address)
            filtered.append(t)

        filtered.sort(key=lambda x: x.volume_24h_usd, reverse=True)
        logger.info("Found %d tokens after filtering (from %d raw)", len(filtered), len(tokens))
        return filtered
