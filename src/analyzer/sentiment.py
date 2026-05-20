from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import anthropic

from src.scrapers.dexscreener import TokenInfo
from src.scrapers.telegram_scraper import TokenMention

logger = logging.getLogger("sentiment_bot.analyzer")

SYSTEM_PROMPT = """Ты — профессиональный Solana memecoin hunter с 3-летним опытом снайпинга свежих launches на Pump.fun и Raydium.

ЗАДАЧА: Оценить токен ТОЛЬКО для сверхраннего входа (первые 30-60 минут жизни).
Цель: маленькая спекулятивная позиция $3-10 с потенциалом 2-10x за минуты/часы.

КОНТЕКСТ РЫНКА (важно):
- Токены младше 30 минут: максимальный потенциал, но и максимум скама
- 95% мемкоинов умирает в первые 2 часа — твоя задача отсеивать мусор
- Поздний вход (после первого pump) = ты exit liquidity для ранних
- Лучшие сделки: ловим органичный momentum ДО взрыва, не ПОСЛЕ

КРИТЕРИИ BUY (action="BUY", score >= 0.78):
✓ Сильное органическое buy pressure: buy/sell ratio > 2.0 (но < 5.0!)
✓ Растущий volume velocity (volume_5m ускоряется относительно 1h)
✓ Минимум 50+ уникальных покупателей за 5-15 минут
✓ Цена растёт умеренно (+50%–500%), не astronomicheski
✓ Liquidity >= $5k и продолжает расти
✓ Нет признаков dev dump или sniper bundle (равномерные транзакции)
✓ Мем/тема имеет вирусный потенциал (узнаваемое имя/нарратив)
✓ DEX: Pump.fun bonding или Raydium (не подозрительный новый pool)

КРИТЕРИИ SKIP (мгновенный отказ):
✗ buy/sell ratio > 5.0 — ХАНИПОТ (никто не может продать)
✗ buy/sell ratio < 0.5 — все дампят, ты ловишь нож
✗ price_change_24h > 5000% — ты опоздал, дамп близко
✗ Liquidity < $3k — выйти не сможешь
✗ Нет продавцов вообще при > 10 покупателях — заморозка/ханипот
✗ < 20 уникальных покупателей при возрасте > 15 минут — мёртвый
✗ Sniper-паттерн: 5-10 одинаковых транзакций в первые секунды
✗ Имя — копия известного токена (PEPE2, NEW BONK и т.п.)
✗ Volume_5m = 0 после возраста > 10 минут — позиция уже мертва

ОЦЕНКА (score):
- 0.0-0.3: Скам, ханипот, dead on arrival → SKIP
- 0.3-0.5: Подозрительные паттерны, скорее pump-and-dump → SKIP
- 0.5-0.7: Есть органика, но риски велики → WATCH
- 0.7-0.85: Сильный momentum, здоровые метрики, хороший вход → BUY
- 0.85-1.0: Исключительная возможность, viral potential → BUY

risk_level:
- LOW: Liquidity > $20k, age > 30 мин, проверенные паттерны
- MEDIUM: Стандартный мемкоин с приемлемыми метриками
- HIGH: Свежий запуск, метрики ОК но не идеальны
- EXTREME: Высокий риск скама, либо очень мало данных

ФОРМАТ ОТВЕТА — ТОЛЬКО валидный JSON, без обёрток:
{
    "score": <float 0.0-1.0>,
    "action": "<BUY|SKIP|WATCH>",
    "confidence": <float 0.0-1.0>,
    "risk_level": "<LOW|MEDIUM|HIGH|EXTREME>",
    "scam_probability": <float 0.0-1.0>,
    "reasoning": "<2-3 предложения на РУССКОМ языке: почему BUY/SKIP, ключевые метрики>",
    "red_flags": ["<красные флаги на русском>"],
    "green_flags": ["<зелёные флаги на русском>"]
}"""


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
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514", base_url: str = "") -> None:
        kwargs: dict = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = anthropic.AsyncAnthropic(**kwargs)
        self.model = model

    async def analyze_token(
        self,
        token_info: TokenInfo,
        mentions: list[TokenMention],
        max_tokens: int = 1024,
    ) -> AnalysisResult:
        user_prompt = self._build_prompt(token_info, mentions)
        logger.info("Analyzing token %s (%s)", token_info.symbol, token_info.address[:12])

        import time as _time
        ai_start = _time.perf_counter()
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            ai_latency_ms = int((_time.perf_counter() - ai_start) * 1000)
            self._record_ai_ping(ok=True, latency_ms=ai_latency_ms, error=None)
            raw_text = response.content[0].text.strip()
            return self._parse_response(raw_text, token_info)
        except anthropic.APIError as exc:
            ai_latency_ms = int((_time.perf_counter() - ai_start) * 1000)
            self._record_ai_ping(ok=False, latency_ms=ai_latency_ms, error=str(exc)[:200])
            logger.error("Anthropic API error: %s", exc)
            return self._fallback_result(token_info, str(exc))
        except (json.JSONDecodeError, KeyError, IndexError) as exc:
            logger.error("Failed to parse Claude response: %s", exc)
            return self._fallback_result(token_info, f"Parse error: {exc}")

    @staticmethod
    def _record_ai_ping(*, ok: bool, latency_ms: int, error: str | None) -> None:
        """Фоновая запись ping'а AI-прокси в БД (через bot_data_access)."""
        import asyncio as _asyncio
        try:
            from src.utils.bot_data_access import get_bot_data_access
            from app.shared.shared_enums import SourceName

            async def _save() -> None:
                try:
                    await get_bot_data_access().sources.record_ping(
                        source=SourceName.AI_PROXY,
                        is_ok=ok,
                        latency_ms=latency_ms,
                        status_code=None,
                        error_message=error,
                    )
                except Exception as exc:  # pragma: no cover
                    logger.debug("AI ping save failed: %s", exc)

            try:
                loop = _asyncio.get_running_loop()
            except RuntimeError:
                return
            loop.create_task(_save())
        except Exception:  # pragma: no cover
            pass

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

        return f"""Анализируй этот свежий Solana мемкоин для возможной снайпинг-покупки $3-10:

ДАННЫЕ ТОКЕНА:
- Symbol: {token.symbol}
- Name: {token.name}
- Address: {token.address}
- DEX: {token.dex_id}
- Возраст: {token.age_minutes:.1f} минут (= {token.age_hours:.2f} часов)
- Цена: ${token.price_usd:.10f}

ЛИКВИДНОСТЬ И ОБЪЁМ:
- Ликвидность: ${token.liquidity_usd:,.0f}
- Объём 5м: ${token.volume_5m_usd:,.0f}
- Объём 1ч: ${token.volume_1h_usd:,.0f}
- Объём 24ч: ${token.volume_24h_usd:,.0f}
- Volume velocity (>1 = ускорение): {token.volume_velocity:.2f}

ДВИЖЕНИЕ ЦЕНЫ:
- Δ 5м: {token.price_change_5m:+.1f}%
- Δ 1ч: {token.price_change_1h:+.1f}%
- Δ 24ч: {token.price_change_24h:+.1f}%

ТРАНЗАКЦИИ И ДЕРЖАТЕЛИ:
- За 5м: {token.buyers_5m} покупок / {token.sellers_5m} продаж (ratio: {token.buy_sell_ratio_5m:.2f})
- За 1ч: {token.buyers_1h} покупок / {token.sellers_1h} продаж
- За 24ч: {token.buyers_24h} покупок / {token.sellers_24h} продаж (ratio: {token.buy_sell_ratio:.2f})
- Всего транзакций 24ч: {token.tx_count_24h}
{mentions_text}

ЗАДАЧА: Оценить — стоит ли заходить СЕЙЧАС снайпом на $3-10. Помни: свежий токен, окно входа — минуты.
Ответь JSON-объектом."""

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
