from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

logger = logging.getLogger("sentiment_bot.reddit")

SOLANA_ADDRESS_RE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
CASHTAG_RE = re.compile(r"\$([A-Z]{2,10})\b")

DEFAULT_SUBREDDITS = [
    "CryptoMoonShots",
    "solana",
    "memecoin",
    "SolanaMemeCoins",
]


@dataclass
class RedditMention:
    token_symbol: str
    token_address: str
    subreddit: str
    title: str
    body: str
    author: str
    score: int
    num_comments: int
    timestamp: datetime
    url: str


class RedditScraper:
    def __init__(
        self,
        client_id: str = "",
        client_secret: str = "",
        subreddits: list[str] | None = None,
        limit_per_sub: int = 25,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.subreddits = subreddits or DEFAULT_SUBREDDITS
        self.limit_per_sub = limit_per_sub
        self._access_token: str = ""
        self._http = httpx.AsyncClient(timeout=20.0)

    async def close(self) -> None:
        await self._http.aclose()

    async def _authenticate(self) -> bool:
        if not self.client_id or not self.client_secret:
            return False

        try:
            resp = await self._http.post(
                "https://www.reddit.com/api/v1/access_token",
                data={"grant_type": "client_credentials"},
                auth=(self.client_id, self.client_secret),
                headers={"User-Agent": "crypto-sentiment-bot/0.1"},
            )
            resp.raise_for_status()
            data = resp.json()
            self._access_token = data.get("access_token", "")
            return bool(self._access_token)
        except httpx.HTTPError as exc:
            logger.warning("Reddit auth failed: %s", exc)
            return False

    async def scan_subreddits(self) -> list[RedditMention]:
        if self.client_id and self.client_secret:
            authenticated = await self._authenticate()
            if authenticated:
                return await self._scan_authenticated()

        return await self._scan_public()

    async def _scan_authenticated(self) -> list[RedditMention]:
        mentions: list[RedditMention] = []
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "User-Agent": "crypto-sentiment-bot/0.1",
        }

        for sub in self.subreddits:
            try:
                resp = await self._http.get(
                    f"https://oauth.reddit.com/r/{sub}/new.json",
                    params={"limit": self.limit_per_sub},
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
                posts = data.get("data", {}).get("children", [])
                mentions.extend(self._parse_posts(posts, sub))
            except httpx.HTTPError as exc:
                logger.warning("Reddit API error for r/%s: %s", sub, exc)

        logger.info("Reddit (auth): found %d mentions across %d subs",
                     len(mentions), len(self.subreddits))
        return mentions

    async def _scan_public(self) -> list[RedditMention]:
        mentions: list[RedditMention] = []

        for sub in self.subreddits:
            try:
                resp = await self._http.get(
                    f"https://www.reddit.com/r/{sub}/new.json",
                    params={"limit": self.limit_per_sub},
                    headers={"User-Agent": "crypto-sentiment-bot/0.1"},
                )
                resp.raise_for_status()
                data = resp.json()
                posts = data.get("data", {}).get("children", [])
                mentions.extend(self._parse_posts(posts, sub))
            except httpx.HTTPError as exc:
                logger.warning("Reddit public fetch error for r/%s: %s", sub, exc)

        logger.info("Reddit (public): found %d mentions across %d subs",
                     len(mentions), len(self.subreddits))
        return mentions

    def _parse_posts(
        self, posts: list[dict], subreddit: str
    ) -> list[RedditMention]:
        mentions: list[RedditMention] = []

        for post in posts:
            item = post.get("data", {})
            title = str(item.get("title", ""))
            body = str(item.get("selftext", ""))
            combined = f"{title} {body}"

            addresses = SOLANA_ADDRESS_RE.findall(combined)
            cashtags = CASHTAG_RE.findall(combined)

            if not addresses and not cashtags:
                continue

            ts = item.get("created_utc", 0)
            timestamp = datetime.fromtimestamp(ts, tz=timezone.utc)

            address = addresses[0] if addresses else ""
            symbol = cashtags[0] if cashtags else ""

            mentions.append(
                RedditMention(
                    token_symbol=symbol,
                    token_address=address,
                    subreddit=subreddit,
                    title=title[:200],
                    body=body[:500],
                    author=str(item.get("author", "")),
                    score=int(item.get("score", 0)),
                    num_comments=int(item.get("num_comments", 0)),
                    timestamp=timestamp,
                    url=f"https://reddit.com{item.get('permalink', '')}",
                )
            )

        return mentions
