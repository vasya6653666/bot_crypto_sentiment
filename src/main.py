from __future__ import annotations

import asyncio
import logging
import signal
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.analyzer.sentiment import AnalysisResult, SentimentAnalyzer
from src.config import BotConfig
from src.notifier.telegram_bot import TelegramNotifier
from src.scrapers.dexscreener import DexScreenerScraper, TokenInfo
from src.scrapers.pumpfun import PumpfunScraper
from src.scrapers.reddit import RedditScraper
from src.scrapers.telegram_scraper import TelegramScraper, TokenMention
from src.trader.jupiter import JupiterTrader
from src.utils.bot_data_access import get_bot_data_access
from src.utils.db import Portfolio, Trade
from src.utils.logger import setup_logger
from app.shared.shared_enums import BotDecision

logger = logging.getLogger("sentiment_bot")


class SentimentBot:
    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self._data = get_bot_data_access()
        self.portfolio = Portfolio(self._data)
        self._running = False

        self.dex_scraper = DexScreenerScraper(
            chain=config.dexscreener.chain,
            min_liquidity=config.dexscreener.min_liquidity_usd,
            min_volume=config.dexscreener.min_volume_24h_usd,
            max_age_hours=config.dexscreener.max_token_age_hours,
            min_buy_sell_ratio=config.dexscreener.min_buy_sell_ratio,
        )

        self.analyzer = SentimentAnalyzer(
            api_key=config.analyzer.anthropic_api_key,
            model=config.analyzer.model,
            base_url=config.analyzer.base_url,
        )

        self.pumpfun: PumpfunScraper | None = None
        if config.pumpfun.enabled:
            self.pumpfun = PumpfunScraper(
                min_market_cap=config.pumpfun.min_market_cap_usd,
                max_age_hours=config.pumpfun.max_age_hours,
                limit=config.pumpfun.limit,
            )

        self.reddit: RedditScraper | None = None
        if config.reddit.enabled:
            self.reddit = RedditScraper(
                client_id=config.reddit.client_id,
                client_secret=config.reddit.client_secret,
                subreddits=config.reddit.subreddits,
                limit_per_sub=config.reddit.limit_per_subreddit,
            )

        self.telegram: TelegramScraper | None = None
        if config.telegram.api_id and config.telegram.api_hash:
            self.telegram = TelegramScraper(
                api_id=config.telegram.api_id,
                api_hash=config.telegram.api_hash,
                channels=config.telegram.channels,
                session_name=config.telegram.session_name,
            )

        self.trader: JupiterTrader | None = None
        if config.solana.private_key:
            self.trader = JupiterTrader(
                private_key=config.solana.private_key,
                rpc_url=config.solana.rpc_url,
                slippage_bps=config.trading.slippage_bps,
                max_position_usd=config.trading.max_position_usd,
            )

        self.notifier: TelegramNotifier | None = None
        if config.notifier.enabled and config.notifier.bot_token:
            self.notifier = TelegramNotifier(
                bot_token=config.notifier.bot_token,
                chat_id=config.notifier.chat_id,
                admin_chat_id=config.notifier.admin_chat_id,
            )

        # Дедупликация анализа: храним адрес → время последнего анализа.
        # Без TTL бот молчал бы вечно, пока DexScreener не выдаст новый
        # адрес. С TTL=30 мин токен переоценивается, если так и остался
        # в выдаче — за полчаса метрики Fresh Launch сильно меняются.
        self._analyzed_tokens: dict[str, float] = {}
        self._reanalyze_after_sec: float = 30 * 60
        self._daily_loss: float = 0.0
        self._last_trade_time: float = 0.0

    async def start(self) -> None:
        logger.info("=" * 60)
        logger.info("Crypto Sentiment Bot starting...")
        logger.info("=" * 60)
        self._running = True

        # Миграция подписчиков из JSON в БД (один раз, идемпотентно)
        if self.notifier:
            await self.notifier.migrate_legacy_subscribers()

        await self.portfolio.refresh()

        if self.telegram:
            try:
                await self.telegram.start()
                logger.info("Telegram scraper connected")
            except Exception as exc:
                logger.warning("Telegram connection failed: %s (continuing without it)", exc)
                self.telegram = None

        sources: list[str] = ["DEX Screener"]
        if self.pumpfun:
            sources.append("Pump.fun")
        if self.reddit:
            sources.append("Reddit")
        if self.telegram:
            sources.append("Telegram")
        logger.info("Active data sources: %s", ", ".join(sources))

        if self.trader:
            sol_balance = await self.trader.get_sol_balance()
            sol_price = await self.trader.get_sol_price_usd()
            logger.info("Wallet balance: %.4f SOL (~$%.2f)", sol_balance, sol_balance * sol_price)
        else:
            logger.warning("No Solana private key configured — running in DRY RUN mode")

        self._log_portfolio_status()

        if self.notifier:
            ok = await self.notifier.ensure_chat_id()
            if ok:
                sources = self._active_sources()
                startup_msg = self.notifier.format_startup(
                    dry_run=self.trader is None,
                    sources=sources,
                    budget=self.config.trading.total_budget_usd,
                    open_positions=len(self.portfolio.open_trades),
                )
                await self.notifier.send_message(startup_msg)
                logger.info("Telegram notifier connected")
            else:
                logger.warning("Telegram notifier: no subscribers — send /start to your bot!")

        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._handle_shutdown)

        logger.info("Starting main loop (interval: %ds)", self.config.scan_interval_seconds)
        while self._running:
            try:
                await self._run_cycle()
            except Exception as exc:
                logger.error("Cycle error: %s", exc, exc_info=True)
                if self.notifier:
                    await self.notifier.notify_admin_error(f"Ошибка цикла: {exc}")
            await asyncio.sleep(self.config.scan_interval_seconds)

    async def stop(self) -> None:
        logger.info("Shutting down...")
        self._running = False
        if self.telegram:
            await self.telegram.stop()
        await self.dex_scraper.close()
        if self.pumpfun:
            await self.pumpfun.close()
        if self.reddit:
            await self.reddit.close()
        if self.trader:
            await self.trader.close()
        if self.notifier:
            await self.notifier.close()
        logger.info("Bot stopped. Final P&L: $%.2f", self.portfolio.total_pnl_usd)

    def _handle_shutdown(self) -> None:
        logger.info("Shutdown signal received")
        self._running = False

    async def _run_cycle(self) -> None:
        logger.info("-" * 40)
        logger.info("Starting scan cycle at %s", datetime.now(timezone.utc).isoformat())

        # Каждый цикл подтягиваем актуальное состояние из БД (на случай ручных
        # действий через панель управления).
        await self.portfolio.refresh()

        await self._check_open_positions()

        tokens = await self._discover_tokens()
        if not tokens:
            logger.info("No new tokens found this cycle")
            return

        mentions = await self._gather_mentions(tokens)

        for token in tokens:
            now_ts = time.time()
            last_ts = self._analyzed_tokens.get(token.address)
            if last_ts is not None and (now_ts - last_ts) < self._reanalyze_after_sec:
                continue

            token_mentions = mentions.get(token.address, [])
            analysis = await self.analyzer.analyze_token(
                token,
                token_mentions,
                max_tokens=self.config.analyzer.max_tokens,
            )
            self._analyzed_tokens[token.address] = now_ts

            # Ансамбль критериев входа: action + score + confidence + scam + risk
            cfg_a = self.config.analyzer
            should_buy = (
                analysis.action == "BUY"
                and analysis.score >= cfg_a.min_score_to_buy
                and analysis.confidence >= cfg_a.min_confidence
                and analysis.scam_probability <= cfg_a.max_scam_probability
                and not (cfg_a.block_extreme_risk and analysis.risk_level == "EXTREME")
            )

            # Бюджет/лимиты — отдельная причина пропуска
            budget_ok = self._can_open_position()
            decision_kind, decision_reason = self._classify_decision(
                analysis, should_buy, budget_ok
            )

            # Пишем сигнал в БД (даже SKIP — для аналитики и фронта)
            decision_id = await self._data.signals.record_decision(
                token_address=token.address,
                token_symbol=token.symbol,
                token_age_minutes=float(token.age_minutes),
                ai_action=analysis.action,
                ai_score=analysis.score,
                ai_confidence=analysis.confidence,
                ai_risk_level=analysis.risk_level,
                ai_scam_probability=analysis.scam_probability,
                ai_reasoning=analysis.reasoning,
                ai_red_flags=analysis.red_flags,
                ai_green_flags=analysis.green_flags,
                ai_raw_response={
                    "score": analysis.score,
                    "action": analysis.action,
                    "confidence": analysis.confidence,
                    "risk_level": analysis.risk_level,
                    "scam_probability": analysis.scam_probability,
                    "reasoning": analysis.reasoning,
                    "red_flags": analysis.red_flags,
                    "green_flags": analysis.green_flags,
                },
                bot_decision=decision_kind,
                bot_decision_reason=decision_reason,
                snapshot=self._build_token_snapshot(token, mentions.get(token.address, [])),
            )

            if should_buy and budget_ok:
                bought = await self._execute_buy(token, analysis, decision_id)
                if bought or not self.trader:
                    await self._notify_buy_signal(token, analysis, weak=False)
            else:
                logger.info(
                    "SKIP %s: %s | %s",
                    token.symbol,
                    decision_reason or "ok",
                    analysis.reasoning[:80],
                )
                # Слабый сигнал отправляем в двух случаях:
                #  1) AI вернул BUY, но хотя бы один из ансамбль-фильтров отсёк.
                #  2) AI вернул BUY и фильтры прошли, но не пускает только
                #     бюджет/лимит позиций (`budget_ok=False`).
                # Цель — не «глотать» рекомендации Claude молчком, когда
                # лимит достигнут: пользователь должен видеть, что бот считает
                # этот токен интересным, и решать сам.
                if analysis.action == "BUY" and (not should_buy or not budget_ok):
                    await self._notify_buy_signal(token, analysis, weak=True)

    @staticmethod
    def _classify_decision(
        analysis: AnalysisResult,
        should_buy: bool,
        budget_ok: bool,
    ) -> tuple[BotDecision, str | None]:
        """Сводим решение бота к доменному коду + краткое объяснение."""
        if should_buy and budget_ok:
            return BotDecision.BUY_EXECUTED, None

        if should_buy and not budget_ok:
            return BotDecision.SKIP_BY_BUDGET, "Лимиты бюджета/cooldown/одновременных позиций"

        if analysis.action == "BUY":
            # AI BUY, но фильтры строже отсекли
            return BotDecision.SKIP_BY_FILTER, "AI BUY, но не прошли пороги фильтров"

        if analysis.action == "WATCH":
            return BotDecision.SKIP_BY_AI, "AI WATCH"

        return BotDecision.SKIP_BY_AI, "AI SKIP"

    @staticmethod
    def _build_token_snapshot(token: TokenInfo, mentions: list[TokenMention]) -> dict:
        """Собирает snapshot токена для signals_token_snapshots."""
        pair_created_at = datetime.fromtimestamp(
            time.time() - token.age_hours * 3600, tz=timezone.utc
        )
        return {
            "liquidity_usd": token.liquidity_usd,
            "volume_5m_usd": token.volume_5m_usd,
            "volume_1h_usd": token.volume_1h_usd,
            "volume_24h_usd": token.volume_24h_usd,
            "txns_5m_buys": token.buyers_5m,
            "txns_5m_sells": token.sellers_5m,
            "txns_24h_buys": token.buyers_24h,
            "txns_24h_sells": token.sellers_24h,
            "buy_sell_ratio_24h": token.buy_sell_ratio,
            "holders_count": getattr(token, "holders_count", None),
            "price_change_5m": token.price_change_5m,
            "price_change_1h": token.price_change_1h,
            "price_change_24h": token.price_change_24h,
            "pair_created_at": pair_created_at,
            "mentions_telegram": sum(1 for m in mentions if "tg" in m.channel.lower()),
            "mentions_reddit": sum(1 for m in mentions if m.channel.lower().startswith("r/")),
            "raw_metrics": {
                "dex_id": token.dex_id,
                "price_usd": token.price_usd,
                "tx_count_24h": token.tx_count_24h,
                "volume_velocity": token.volume_velocity,
            },
        }

    async def _discover_tokens(self) -> list[TokenInfo]:
        all_tokens: list[TokenInfo] = []
        seen: set[str] = set()

        try:
            trending = await self.dex_scraper.get_trending_tokens()
            for t in trending:
                if t.address not in seen:
                    all_tokens.append(t)
                    seen.add(t.address)
        except Exception as exc:
            logger.warning("Failed to fetch trending tokens: %s", exc)

        try:
            new_pairs = await self.dex_scraper.get_new_pairs()
            for t in new_pairs:
                if t.address not in seen:
                    all_tokens.append(t)
                    seen.add(t.address)
        except Exception as exc:
            logger.warning("Failed to fetch new pairs: %s", exc)

        if self.pumpfun:
            try:
                pf_tokens = await self.pumpfun.get_trending_coins()
                pf_tokens += await self.pumpfun.get_king_of_the_hill()
                for pf in pf_tokens:
                    if pf.address not in seen:
                        seen.add(pf.address)
                        info = await self._pumpfun_to_tokeninfo(pf.address)
                        if info:
                            all_tokens.append(info)
            except Exception as exc:
                logger.warning("Pump.fun scrape failed: %s", exc)

        already_open = {t.token_address for t in self.portfolio.open_trades}
        all_tokens = [t for t in all_tokens if t.address not in already_open]

        logger.info("Discovered %d candidate tokens", len(all_tokens))
        return all_tokens[:20]

    async def _pumpfun_to_tokeninfo(self, address: str) -> TokenInfo | None:
        try:
            info_list = await self.dex_scraper.get_token_info(address)
            if info_list:
                return info_list[0]
        except Exception as exc:
            logger.debug("Could not fetch DEX data for pump.fun token %s: %s", address[:12], exc)
        return None

    async def _gather_mentions(
        self, tokens: list[TokenInfo]
    ) -> dict[str, list[TokenMention]]:
        mentions_by_address: dict[str, list[TokenMention]] = {}

        if self.telegram:
            try:
                all_mentions = await self.telegram.scan_channels()
                for mention in all_mentions:
                    addr = mention.token_address
                    if addr:
                        mentions_by_address.setdefault(addr, []).append(mention)
                    for token in tokens:
                        if (
                            mention.token_symbol
                            and mention.token_symbol.upper() == token.symbol.upper()
                        ):
                            mentions_by_address.setdefault(token.address, []).append(mention)
            except Exception as exc:
                logger.warning("Telegram scan failed: %s", exc)

        if self.reddit:
            try:
                reddit_mentions = await self.reddit.scan_subreddits()
                for rm in reddit_mentions:
                    tm = TokenMention(
                        token_symbol=rm.token_symbol,
                        token_address=rm.token_address,
                        channel=f"r/{rm.subreddit}",
                        message_text=(
                            f"{rm.title} | {rm.body[:200]}"
                            f" [score:{rm.score} comments:{rm.num_comments}]"
                        ),
                        timestamp=rm.timestamp,
                    )
                    addr = rm.token_address
                    if addr:
                        mentions_by_address.setdefault(addr, []).append(tm)
                    for token in tokens:
                        if (
                            rm.token_symbol
                            and rm.token_symbol.upper() == token.symbol.upper()
                        ):
                            mentions_by_address.setdefault(token.address, []).append(tm)
            except Exception as exc:
                logger.warning("Reddit scan failed: %s", exc)

        return mentions_by_address

    async def _check_open_positions(self) -> None:
        for trade in list(self.portfolio.open_trades):
            try:
                info_list = await self.dex_scraper.get_token_info(trade.token_address)
                if not info_list:
                    continue
                current_price = info_list[0].price_usd
                if current_price <= 0:
                    continue

                # Обновляем максимум цены для trailing stop
                new_highest = max(trade.highest_price_usd, current_price)
                await self.portfolio.update_position_price(
                    trade.id,
                    current_price_usd=current_price,
                    highest_price_usd=new_highest,
                )

                pnl_pct = ((current_price - trade.entry_price_usd) / trade.entry_price_usd) * 100
                drawdown_from_peak = 0.0
                if new_highest > 0:
                    drawdown_from_peak = ((new_highest - current_price) / new_highest) * 100

                tp_target = trade.entry_price_usd * self.config.trading.take_profit_multiplier

                # 1) Частичный TP при x2
                if not trade.partial_taken and current_price >= trade.entry_price_usd * 2.0:
                    logger.info(
                        "PARTIAL TP: %s достиг x2 ($%.10f), снимаем 50%%",
                        trade.token_symbol, current_price,
                    )
                    half = trade.amount_tokens / 2
                    tx_sig = "DRY_RUN"
                    if self.trader:
                        result = await self.trader.sell_token(trade.token_address, half)
                        if not result.success:
                            logger.warning("Partial TP failed: %s", result.error)
                            continue
                        tx_sig = result.tx_signature
                    await self.portfolio.record_partial_tp(
                        trade,
                        price_usd=current_price,
                        amount_token=half,
                        tx_signature=tx_sig if tx_sig != "DRY_RUN" else None,
                    )
                    if self.notifier:
                        msg = (
                            f"＋ <b>ЧАСТИЧНЫЙ TP │ ${trade.token_symbol}</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n\n"
                            f"▸ Снято 50%% позиции при +100%%\n"
                            f"▸ Цена: <code>${current_price:.10f}</code>\n"
                            f"▸ Остаток продолжает работать с trailing stop\n"
                        )
                        await self.notifier.send_message(msg)

                # 2) Полный TP
                if current_price >= tp_target:
                    logger.info(
                        "TAKE PROFIT: %s at $%.10f (+%.1f%%)",
                        trade.token_symbol, current_price, pnl_pct,
                    )
                    await self._execute_sell(trade, current_price, "closed_tp")
                    continue

                # 3) Trailing stop (после x1.5 при просадке от пика 25%)
                if (
                    current_price > trade.entry_price_usd * 1.5
                    and drawdown_from_peak >= 25.0
                ):
                    logger.info(
                        "TRAILING STOP: %s at $%.10f (peak: $%.10f, dd: %.1f%%)",
                        trade.token_symbol, current_price, new_highest, drawdown_from_peak,
                    )
                    await self._execute_sell(trade, current_price, "closed_trailing")
                    continue

                # 4) Stop-loss
                if pnl_pct <= -self.config.trading.stop_loss_percent:
                    logger.info(
                        "STOP LOSS: %s at $%.10f (%.1f%%)",
                        trade.token_symbol, current_price, pnl_pct,
                    )
                    await self._execute_sell(trade, current_price, "closed_sl")
                    self._daily_loss += abs(trade.position_usd * pnl_pct / 100)
                    continue

                logger.info(
                    "HOLD: %s price=$%.10f pnl=%+.1f%% peak=$%.10f dd=%.1f%%",
                    trade.token_symbol, current_price, pnl_pct, new_highest, drawdown_from_peak,
                )
            except Exception as exc:
                logger.warning("Error checking position %s: %s", trade.token_symbol, exc)

    async def _execute_buy(
        self,
        token: TokenInfo,
        analysis: AnalysisResult,
        signal_decision_id: uuid.UUID,
    ) -> bool:
        amount_usd = min(
            self.config.trading.max_position_usd,
            self.config.trading.total_budget_usd - self.portfolio.open_positions_value,
        )
        if amount_usd < 1.0:
            logger.info("Insufficient budget for new position")
            return False

        logger.info(
            "BUY SIGNAL: %s (score=%.2f, confidence=%.2f) — investing $%.2f",
            token.symbol, analysis.score, analysis.confidence, amount_usd,
        )

        tx_sig = "DRY_RUN"
        if self.trader:
            sol_price = await self.trader.get_sol_price_usd()
            if sol_price <= 0:
                logger.error("Cannot get SOL price, aborting buy")
                if self.notifier:
                    await self.notifier.notify_admin_error("Не удалось получить цену SOL")
                return False
            result = await self.trader.buy_token(token.address, amount_usd, sol_price)
            if not result.success:
                logger.error("Buy failed: %s", result.error)
                if self.notifier:
                    await self.notifier.notify_admin_error(
                        f"Покупка {token.symbol} не удалась: {result.error}"
                    )
                return False
            tx_sig = result.tx_signature

        amount_tokens = amount_usd / token.price_usd if token.price_usd > 0 else 0
        await self.portfolio.open_position(
            token_address=token.address,
            token_symbol=token.symbol,
            token_name=token.name,
            pair_address=getattr(token, "pair_address", None),
            entry_price_usd=token.price_usd,
            amount_tokens=amount_tokens,
            amount_usd=amount_usd,
            sentiment_score=analysis.score,
            analysis_summary=analysis.reasoning,
            entry_tx=tx_sig,
            is_dry_run=self.trader is None,
            signal_decision_id=signal_decision_id,
        )
        self._last_trade_time = asyncio.get_event_loop().time()

        logger.info(
            "BOUGHT %s: $%.2f at $%.10f — TX: %s",
            token.symbol, amount_usd, token.price_usd,
            tx_sig[:20] if len(tx_sig) > 20 else tx_sig,
        )
        return True

    async def _notify_buy_signal(
        self, token: TokenInfo, analysis: AnalysisResult, weak: bool = False
    ) -> None:
        if not self.notifier:
            return
        msg = self.notifier.format_signal(
            symbol=token.symbol,
            address=token.address,
            price_usd=token.price_usd,
            score=analysis.score,
            confidence=analysis.confidence,
            risk_level=analysis.risk_level,
            scam_probability=analysis.scam_probability,
            reasoning=analysis.reasoning,
            red_flags=analysis.red_flags,
            green_flags=analysis.green_flags,
            liquidity_usd=token.liquidity_usd,
            volume_24h_usd=token.volume_24h_usd,
            price_change_1h=token.price_change_1h,
            weak=weak,
        )
        await self.notifier.send_message(msg)

    async def _execute_sell(
        self, trade: Trade, current_price: float, reason: str
    ) -> None:
        tx_sig = "DRY_RUN"
        if self.trader:
            tokens_to_sell = trade.amount_remaining if trade.partial_taken else trade.amount_tokens
            result = await self.trader.sell_token(trade.token_address, tokens_to_sell)
            if not result.success:
                logger.error("Sell failed for %s: %s", trade.token_symbol, result.error)
                if self.notifier:
                    await self.notifier.notify_admin_error(
                        f"Продажа {trade.token_symbol} не удалась: {result.error}"
                    )
                return
            tx_sig = result.tx_signature

        closed = await self.portfolio.close_position(
            trade,
            exit_price_usd=current_price,
            exit_tx=tx_sig,
            reason=reason,
        )
        logger.info(
            "SOLD %s: P&L $%.4f (%s) — TX: %s",
            closed.token_symbol, closed.pnl_usd, reason,
            tx_sig[:20] if len(tx_sig) > 20 else tx_sig,
        )
        await self._notify_sell_signal(closed, current_price, closed.pnl_usd, reason)

    def _can_open_position(self) -> bool:
        if len(self.portfolio.open_trades) >= self.config.trading.max_concurrent_positions:
            return False
        if self._daily_loss >= self.config.trading.daily_loss_limit_usd:
            return False
        if self.portfolio.open_positions_value >= self.config.trading.total_budget_usd:
            return False
        loop = asyncio.get_event_loop()
        elapsed = loop.time() - self._last_trade_time
        if elapsed < self.config.trading.cooldown_seconds:
            return False
        return True

    async def _notify_sell_signal(
        self,
        trade: Trade,
        exit_price: float,
        pnl_usd: float,
        reason: str,
    ) -> None:
        if not self.notifier:
            return
        pnl_pct = (
            ((exit_price - trade.entry_price_usd) / trade.entry_price_usd) * 100
            if trade.entry_price_usd > 0 else 0
        )
        msg = self.notifier.format_sell_signal(
            symbol=trade.token_symbol,
            reason=reason,
            entry_price=trade.entry_price_usd,
            exit_price=exit_price,
            pnl_usd=pnl_usd,
            pnl_pct=pnl_pct,
        )
        await self.notifier.send_message(msg)

    def _active_sources(self) -> list[str]:
        sources = ["DEX Screener"]
        if hasattr(self, "pumpfun") and self.pumpfun:
            sources.append("Pump.fun")
        if hasattr(self, "reddit") and self.reddit:
            sources.append("Reddit")
        if self.telegram:
            sources.append("Telegram")
        return sources

    def _log_portfolio_status(self) -> None:
        logger.info(
            "Portfolio: %d open positions, total invested $%.2f",
            len(self.portfolio.open_trades),
            self.portfolio.open_positions_value,
        )
        logger.info("Total P&L: $%.2f", self.portfolio.total_pnl_usd)


def main() -> None:
    config_path = Path("config.yaml")
    if not config_path.exists():
        print("ERROR: config.yaml not found. Copy config.yaml.example to config.yaml and edit it.")
        sys.exit(1)

    config = BotConfig.from_env_and_yaml(config_path)
    setup_logger("sentiment_bot", config.log_level)

    bot = SentimentBot(config)

    async def run() -> None:
        try:
            await bot.start()
        finally:
            await bot.stop()

    asyncio.run(run())


if __name__ == "__main__":
    main()
