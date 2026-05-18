from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import anthropic

from src.scrapers.dexscreener import TokenInfo
from src.scrapers.telegram_scraper import TokenMention

logger = logging.getLogger("sentiment_bot.analyzer")

SYSTEM_PROMPT = """You are a cryptocurrency analyst AI specializing in memecoin analysis on Solana.
Your job is to evaluate tokens based on social mentions and on-chain data, and determine if they are
worth a small speculative buy ($3-5).

You MUST respond with a valid JSON object only, no extra text. The JSON must have these fields:
{
    "score": <float 0.0-1.0>,
    "action": "<BUY|SKIP|WATCH>",
    "confidence": <float 0.0-1.0>,
    "risk_level": "<LOW|MEDIUM|HIGH|EXTREME>",
    "scam_probability": <float 0.0-1.0>,
    "reasoning": "<string: 2-3 sentences explaining your analysis>",
    "red_flags": ["<list of specific red flags found>"],
    "green_flags": ["<list of positive signals found>"]
}

Scoring guidelines:
- 0.0-0.3: Likely scam or dead project. SKIP.
- 0.3-0.5: Too risky or not enough data. WATCH.
- 0.5-0.7: Some potential but significant risks. WATCH or cautious BUY.
- 0.7-0.9: Good signals, organic growth, reasonable risk. BUY.
- 0.9-1.0: Exceptional opportunity (very rare). BUY.

Red flags to watch for:
- Honeypot patterns (no sells, only buys)
- Extremely low liquidity (<$5k)
- Copy-paste token names of popular tokens
- Bot-like mention patterns (same message across channels)
- Developer wallet holding >20% of supply
- No social media presence
- Token age < 1 hour with suspicious volume

Green flags:
- Organic discussion across multiple channels
- Growing liquidity and volume
- Healthy buy/sell ratio (0.8-1.5)
- Verified contract
- Active community
- Reasonable token distribution"""


@dataclass
class AnalysisResult:
    token_address: str
    token_symbol: str
    score: float
    action: str
    confidence: float
    risk_level: str
    scam_probability: float
    reasoning: str
    red_flags: list[str]
    green_flags: list[str]


class SentimentAnalyzer:
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514") -> None:
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def analyze_token(
        self,
        token_info: TokenInfo,
        mentions: list[TokenMention],
        max_tokens: int = 1024,
    ) -> AnalysisResult:
        user_prompt = self._build_prompt(token_info, mentions)
        logger.info("Analyzing token %s (%s)", token_info.symbol, token_info.address[:12])

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            raw_text = response.content[0].text.strip()
            return self._parse_response(raw_text, token_info)
        except anthropic.APIError as exc:
            logger.error("Anthropic API error: %s", exc)
            return self._fallback_result(token_info, str(exc))
        except (json.JSONDecodeError, KeyError, IndexError) as exc:
            logger.error("Failed to parse Claude response: %s", exc)
            return self._fallback_result(token_info, f"Parse error: {exc}")

    def _build_prompt(self, token: TokenInfo, mentions: list[TokenMention]) -> str:
        mentions_text = ""
        if mentions:
            mentions_text = "\n\nSOCIAL MENTIONS:\n"
            for i, m in enumerate(mentions[:15], 1):
                mentions_text += (
                    f"{i}. Channel: @{m.channel} | "
                    f"Time: {m.timestamp.strftime('%Y-%m-%d %H:%M')} UTC\n"
                    f"   Text: {m.message_text[:200]}\n"
                )
        else:
            mentions_text = "\n\nSOCIAL MENTIONS: No social mentions found for this token."

        return f"""Analyze this Solana memecoin for a potential $3-5 speculative buy:

TOKEN DATA:
- Symbol: {token.symbol}
- Name: {token.name}
- Address: {token.address}
- Price: ${token.price_usd:.10f}
- Liquidity: ${token.liquidity_usd:,.0f}
- 24h Volume: ${token.volume_24h_usd:,.0f}
- Price Change (5m): {token.price_change_5m:+.1f}%
- Price Change (1h): {token.price_change_1h:+.1f}%
- Price Change (24h): {token.price_change_24h:+.1f}%
- Token Age: {token.age_hours:.1f} hours
- DEX: {token.dex_id}
- 24h Transactions: {token.tx_count_24h}
- 24h Buyers: {token.buyers_24h}
- 24h Sellers: {token.sellers_24h}
- Buy/Sell Ratio: {token.buy_sell_ratio:.2f}
{mentions_text}

Provide your analysis as a JSON object."""

    def _parse_response(self, raw: str, token: TokenInfo) -> AnalysisResult:
        cleaned = raw
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1].split("```")[0]
        elif "```" in cleaned:
            cleaned = cleaned.split("```")[1].split("```")[0]

        data = json.loads(cleaned.strip())

        result = AnalysisResult(
            token_address=token.address,
            token_symbol=token.symbol,
            score=float(data["score"]),
            action=str(data["action"]),
            confidence=float(data["confidence"]),
            risk_level=str(data["risk_level"]),
            scam_probability=float(data["scam_probability"]),
            reasoning=str(data["reasoning"]),
            red_flags=list(data.get("red_flags", [])),
            green_flags=list(data.get("green_flags", [])),
        )

        logger.info(
            "Token %s: score=%.2f action=%s risk=%s scam_prob=%.2f",
            token.symbol,
            result.score,
            result.action,
            result.risk_level,
            result.scam_probability,
        )
        return result

    def _fallback_result(self, token: TokenInfo, error: str) -> AnalysisResult:
        return AnalysisResult(
            token_address=token.address,
            token_symbol=token.symbol,
            score=0.0,
            action="SKIP",
            confidence=0.0,
            risk_level="EXTREME",
            scam_probability=1.0,
            reasoning=f"Analysis failed: {error}",
            red_flags=["Analysis error"],
            green_flags=[],
        )
