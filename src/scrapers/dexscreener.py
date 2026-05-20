from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

logger = logging.getLogger("sentiment_bot.dexscreener")


def _record_dexscreener_ping(
    *,
    is_ok: bool,
    latency_ms: int,
    status_code: int | None,
    error_message: str | None,
) -> None:
    """
    Пишет ping в БД через bot_data_access. Не блокирует основной цикл:
    собственный fire-and-forget. Импорт лениво, чтобы избежать циклов.
    """
    try:
        from src.utils.bot_data_access import get_bot_data_access
        from app.shared.shared_enums import SourceName

        async def _save() -> None:
            try:
                await get_bot_data_access().sources.record_ping(
                    source=SourceName.DEXSCREENER,
                    is_ok=is_ok,
                    latency_ms=latency_ms,
                    status_code=status_code,
                    error_message=error_message,
                )
            except Exception as exc:  # pragma: no cover
                logger.debug("record_ping failed: %s", exc)

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        loop.create_task(_save())
    except Exception:  # pragma: no cover
        # пинги не должны валить торговлю
        pass


class _PingingClient:
    """
    Прокси-обёртка над httpx.AsyncClient, которая на каждый запрос
    дополнительно фиксирует ping в БД (фон, не блокирует).
    """

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._inner = client

    async def aclose(self) -> None:
        await self._inner.aclose()

    async def get(self, *args, **kwargs):
        return await self._timed("GET", lambda: self._inner.get(*args, **kwargs))

    async def post(self, *args, **kwargs):
        return await self._timed("POST", lambda: self._inner.post(*args, **kwargs))

    async def _timed(self, _method: str, factory):
        start = time.perf_counter()
        try:
            resp = await factory()
            latency_ms = int((time.perf_counter() - start) * 1000)
            ok = 200 <= resp.status_code < 400
            _record_dexscreener_ping(
                is_ok=ok,
                latency_ms=latency_ms,
                status_code=resp.status_code,
                error_message=None if ok else f"http {resp.status_code}",
            )
            return resp
        except httpx.HTTPError as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            _record_dexscreener_ping(
                is_ok=False,
                latency_ms=latency_ms,
                status_code=None,
                error_message=str(exc)[:200],
            )
            raise

BASE_URL = "https://api.dexscreener.com"


@dataclass
class TokenInfo:
    address: str
    symbol: str
    name: str
    price_usd: float
    liquidity_usd: float
    volume_24h_usd: float
    volume_5m_usd: float
    volume_1h_usd: float
    price_change_5m: float
    price_change_1h: float
    price_change_24h: float
    pair_created_at: datetime | None
    pair_address: str
    dex_id: str
    tx_count_24h: int
    buyers_24h: int
    sellers_24h: int
    buyers_5m: int = 0
    sellers_5m: int = 0
    buyers_1h: int = 0
    sellers_1h: int = 0

    @property
    def age_hours(self) -> float:
        if self.pair_created_at is None:
            return 9999.0
        delta = datetime.now(timezone.utc) - self.pair_created_at
        return delta.total_seconds() / 3600

    @property
    def age_minutes(self) -> float:
        return self.age_hours * 60

    @property
    def buy_sell_ratio(self) -> float:
        if self.sellers_24h == 0:
            return float(self.buyers_24h) if self.buyers_24h > 0 else 0.0
        return self.buyers_24h / self.sellers_24h

    @property
    def buy_sell_ratio_5m(self) -> float:
        """Ratio покупок к продажам за 5 минут — самая свежая динамика."""
        if self.sellers_5m == 0:
            return float(self.buyers_5m) if self.buyers_5m > 0 else 0.0
        return self.buyers_5m / self.sellers_5m

    @property
    def volume_velocity(self) -> float:
        """Ускорение объёма: volume_5m / (volume_1h / 12). > 1 = ускорение."""
        if self.volume_1h_usd <= 0:
            return 0.0
        expected_5m = self.volume_1h_usd / 12
        if expected_5m <= 0:
            return 0.0
        return self.volume_5m_usd / expected_5m


class DexScreenerScraper:
    def __init__(
        self,
        chain: str = "solana",
        min_liquidity: float = 5000.0,
        min_volume: float = 10000.0,
        max_age_hours: float = 0.75,
        min_buy_sell_ratio: float = 0.0,
    ) -> None:
        self.chain = chain
        self.min_liquidity = min_liquidity
        self.min_volume = min_volume
        self.max_age_hours = max_age_hours
        self.min_buy_sell_ratio = min_buy_sell_ratio
        self._client = _PingingClient(
            httpx.AsyncClient(
                base_url=BASE_URL,
                timeout=30.0,
                headers={"User-Agent": "CryptoSentimentBot/0.1"},
            )
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_trending_tokens(self) -> list[TokenInfo]:
        """Получаем свежие токен-профили + buster-токены (boost'нутые)."""
        tokens: list[TokenInfo] = []

        # 1) Свежие профили — самые новые токены, на которые добавили инфо/иконки
        try:
            resp = await self._client.get("/token-profiles/latest/v1")
            resp.raise_for_status()
            profiles = resp.json()
            if isinstance(profiles, list):
                addresses = [
                    p.get("tokenAddress", "")
                    for p in profiles
                    if p.get("chainId") == self.chain and p.get("tokenAddress")
                ]
                # Берём пакетами по 30 (лимит API)
                for i in range(0, len(addresses), 30):
                    batch = addresses[i : i + 30]
                    detail = await self._fetch_tokens_batch(batch)
                    tokens.extend(detail)
        except httpx.HTTPError as exc:
            logger.warning("token-profiles fetch failed: %s", exc)

        # 2) Boosted токены (платные продвижения = более активные)
        try:
            resp = await self._client.get("/token-boosts/latest/v1")
            resp.raise_for_status()
            boosts = resp.json()
            if isinstance(boosts, list):
                addresses = [
                    b.get("tokenAddress", "")
                    for b in boosts
                    if b.get("chainId") == self.chain and b.get("tokenAddress")
                ]
                for i in range(0, len(addresses), 30):
                    batch = addresses[i : i + 30]
                    detail = await self._fetch_tokens_batch(batch)
                    tokens.extend(detail)
        except httpx.HTTPError as exc:
            logger.warning("token-boosts fetch failed: %s", exc)

        return self._filter_tokens(tokens)

    async def _fetch_tokens_batch(self, addresses: list[str]) -> list[TokenInfo]:
        """Получаем данные сразу по списку токенов одним запросом."""
        if not addresses:
            return []
        joined = ",".join(addresses)
        try:
            resp = await self._client.get(f"/tokens/v1/{self.chain}/{joined}")
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list):
                return self._parse_pairs(data)
        except httpx.HTTPError as exc:
            logger.debug("Batch fetch failed: %s", exc)
        return []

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
        """Получаем свежие пары через search-запросы по разным DEX."""
        tokens: list[TokenInfo] = []
        # Ищем по популярным DEX-ключевым словам Solana — выдаст активные пары
        queries = ["SOL", "USDC", "pump"]
        for q in queries:
            try:
                resp = await self._client.get("/latest/dex/search", params={"q": q})
                resp.raise_for_status()
                data = resp.json()
                pairs = data.get("pairs", []) or []
                # Берём только Solana
                solana_pairs = [p for p in pairs if p.get("chainId") == self.chain]
                tokens.extend(self._parse_pairs(solana_pairs))
            except httpx.HTTPError as exc:
                logger.debug("Search '%s' failed: %s", q, exc)
                continue
        return self._filter_tokens(tokens)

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
                txns_5m = txns.get("m5", {})
                txns_1h = txns.get("h1", {})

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
                    volume_5m_usd=float(volume.get("m5", 0) or 0),
                    volume_1h_usd=float(volume.get("h1", 0) or 0),
                    price_change_5m=float(price_change.get("m5", 0) or 0),
                    price_change_1h=float(price_change.get("h1", 0) or 0),
                    price_change_24h=float(price_change.get("h24", 0) or 0),
                    pair_created_at=created_at,
                    pair_address=pair.get("pairAddress", ""),
                    dex_id=pair.get("dexId", ""),
                    tx_count_24h=int(txns_24h.get("buys", 0)) + int(txns_24h.get("sells", 0)),
                    buyers_24h=int(txns_24h.get("buys", 0)),
                    sellers_24h=int(txns_24h.get("sells", 0)),
                    buyers_5m=int(txns_5m.get("buys", 0)),
                    sellers_5m=int(txns_5m.get("sells", 0)),
                    buyers_1h=int(txns_1h.get("buys", 0)),
                    sellers_1h=int(txns_1h.get("sells", 0)),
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
            # Антиханипот: должны быть продавцы (хотя бы единичные)
            if t.sellers_24h == 0 and t.buyers_24h > 5:
                logger.debug("Skip honeypot suspect: %s (no sellers)", t.symbol)
                continue
            # Слишком безумный pump = поздний вход
            if t.price_change_24h > 5000:
                logger.debug("Skip late entry: %s (+%.0f%%)", t.symbol, t.price_change_24h)
                continue
            # Минимальный buy/sell ratio за 24ч (если задан)
            if self.min_buy_sell_ratio > 0 and t.buy_sell_ratio < self.min_buy_sell_ratio:
                continue
            seen_addresses.add(t.address)
            filtered.append(t)

        # Сортируем по свежести (от самых новых) и vol velocity
        filtered.sort(key=lambda x: (x.age_hours, -x.volume_velocity))
        logger.info("Found %d tokens after filtering (from %d raw)", len(filtered), len(tokens))
        return filtered
