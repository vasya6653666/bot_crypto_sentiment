from __future__ import annotations

import asyncio
import logging
import signal
import sys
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
from src.utils.db import Portfolio, Trade
from src.utils.logger import setup_logger

logger = logging.getLogger("sentiment_bot")


class SentimentBot:
    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self.portfolio = Portfolio.load(config.db_path)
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

        self._analyzed_tokens: set[str] = set()
        self._daily_loss: float = 0.0
        self._last_trade_time: float = 0.0

    async def start(self) -> None:
        logger.info("=" * 60)
        logger.info("Crypto Sentiment Bot starting...")
        logger.info("=" * 60)
        self._running = True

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
                logger.info("Telegram notifier connected (chat_id=%s)", self.notifier.chat_id)
            else:
                logger.warning("Telegram notifier: no chat_id — send /start to your bot!")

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
        self.portfolio.save(self.config.db_path)
        logger.info("Bot stopped. Final P&L: $%.2f", self.portfolio.total_pnl_usd)

    def _handle_shutdown(self) -> None:
        logger.info("Shutdown signal received")
        self._running = False

    async def _run_cycle(self) -> None:
        logger.info("-" * 40)
        logger.info("Starting scan cycle at %s", datetime.now(timezone.utc).isoformat())

        await self._check_open_positions()

        tokens = await self._discover_tokens()
        if not tokens:
            logger.info("No new tokens found this cycle")
            return

        mentions = await self._gather_mentions(tokens)

        for token in tokens:
            if token.address in self._analyzed_tokens:
                continue
            if not self._can_open_position():
                logger.info("Cannot open new positions (limits reached)")
                break

            token_mentions = mentions.get(token.address, [])
            analysis = await self.analyzer.analyze_token(
                token,
                token_mentions,
                max_tokens=self.config.analyzer.max_tokens,
            )
            self._analyzed_tokens.add(token.address)

            # Комплексная проверка перед входом — не один score, а ансамбль метрик
            cfg_a = self.config.analyzer
            should_buy = (
                analysis.action == "BUY"
                and analysis.score >= cfg_a.min_score_to_buy
                and analysis.confidence >= cfg_a.min_confidence
                and analysis.scam_probability <= cfg_a.max_scam_probability
                and not (cfg_a.block_extreme_risk and analysis.risk_level == "EXTREME")
            )

            if should_buy:
                bought = await self._execute_buy(token, analysis)
                if bought or not self.trader:
                    await self._notify_buy_signal(token, analysis, weak=False)
            else:
                # Объясняем причину пропуска
                reasons = []
                if analysis.action != "BUY":
                    reasons.append(f"action={analysis.action}")
                if analysis.score < cfg_a.min_score_to_buy:
                    reasons.append(f"score {analysis.score:.2f}<{cfg_a.min_score_to_buy}")
                if analysis.confidence < cfg_a.min_confidence:
                    reasons.append(f"conf {analysis.confidence:.2f}<{cfg_a.min_confidence}")
                if analysis.scam_probability > cfg_a.max_scam_probability:
                    reasons.append(f"scam {analysis.scam_probability:.2f}>{cfg_a.max_scam_probability}")
                if cfg_a.block_extreme_risk and analysis.risk_level == "EXTREME":
                    reasons.append("EXTREME risk")
                logger.info(
                    "SKIP %s: %s | %s",
                    token.symbol,
                    " ".join(reasons) if reasons else "ok",
                    analysis.reasoning[:80],
                )

                # Если AI всё-таки сказал BUY, но мы отфильтровали — шлём слабый сигнал
                if analysis.action == "BUY":
                    await self._notify_buy_signal(token, analysis, weak=True)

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

    async def _pumpfun_to_tokeninfo(
        self, address: str
    ) -> TokenInfo | None:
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
                        if addr not in mentions_by_address:
                            mentions_by_address[addr] = []
                        mentions_by_address[addr].append(mention)

                    for token in tokens:
                        if (
                            mention.token_symbol
                            and mention.token_symbol.upper() == token.symbol.upper()
                        ):
                            if token.address not in mentions_by_address:
                                mentions_by_address[token.address] = []
                            mentions_by_address[token.address].append(mention)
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
                        if addr not in mentions_by_address:
                            mentions_by_address[addr] = []
                        mentions_by_address[addr].append(tm)

                    for token in tokens:
                        if (
                            rm.token_symbol
                            and rm.token_symbol.upper() == token.symbol.upper()
                        ):
                            if token.address not in mentions_by_address:
                                mentions_by_address[token.address] = []
                            mentions_by_address[token.address].append(tm)
            except Exception as exc:
                logger.warning("Reddit scan failed: %s", exc)

        return mentions_by_address

    async def _check_open_positions(self) -> None:
        if not self.trader:
            return

        for trade in self.portfolio.open_trades:
            try:
                info_list = await self.dex_scraper.get_token_info(trade.token_address)
                if not info_list:
                    continue
                current_price = info_list[0].price_usd
                if current_price <= 0:
                    continue

                # Обновляем максимум для trailing stop
                if current_price > trade.highest_price_usd:
                    trade.highest_price_usd = current_price

                pnl_pct = ((current_price - trade.entry_price_usd) / trade.entry_price_usd) * 100
                drawdown_from_peak = 0.0
                if trade.highest_price_usd > 0:
                    drawdown_from_peak = (
                        (trade.highest_price_usd - current_price) / trade.highest_price_usd
                    ) * 100

                tp_target = trade.entry_price_usd * self.config.trading.take_profit_multiplier

                # Частичный TP: при x2 снимаем 50% позиции и перевод в безубыток
                if (
                    not trade.partial_taken
                    and current_price >= trade.entry_price_usd * 2.0
                ):
                    logger.info(
                        "PARTIAL TP: %s достиг x2 ($%.10f), снимаем 50%%",
                        trade.token_symbol,
                        current_price,
                    )
                    half_amount = trade.amount_tokens / 2
                    if self.trader:
                        result = await self.trader.sell_token(trade.token_address, half_amount)
                        if result.success:
                            trade.partial_taken = True
                            trade.amount_remaining = trade.amount_tokens - half_amount
                            self.portfolio.save(self.config.db_path)
                            if self.notifier:
                                msg = (
                                    f"＋ <b>ЧАСТИЧНЫЙ TP │ ${trade.token_symbol}</b>\n"
                                    f"━━━━━━━━━━━━━━━━━━━━\n\n"
                                    f"▸ Снято 50%% позиции при +100%%\n"
                                    f"▸ Цена: <code>${current_price:.10f}</code>\n"
                                    f"▸ Остаток в позиции работает дальше с trailing stop\n"
                                )
                                await self.notifier.send_message(msg)

                # Финальный TP при достижении мультипликатора
                if current_price >= tp_target:
                    logger.info(
                        "TAKE PROFIT: %s at $%.10f (entry: $%.10f, +%.1f%%)",
                        trade.token_symbol,
                        current_price,
                        trade.entry_price_usd,
                        pnl_pct,
                    )
                    await self._execute_sell(trade, current_price, "closed_tp")

                # Trailing stop: после x1.5 — продаём при откате 25% от пика
                elif (
                    current_price > trade.entry_price_usd * 1.5
                    and drawdown_from_peak >= 25.0
                ):
                    logger.info(
                        "TRAILING STOP: %s at $%.10f (peak: $%.10f, drawdown: %.1f%%)",
                        trade.token_symbol,
                        current_price,
                        trade.highest_price_usd,
                        drawdown_from_peak,
                    )
                    await self._execute_sell(trade, current_price, "closed_tp")

                # Обычный stop-loss
                elif pnl_pct <= -self.config.trading.stop_loss_percent:
                    logger.info(
                        "STOP LOSS: %s at $%.10f (entry: $%.10f, %.1f%%)",
                        trade.token_symbol,
                        current_price,
                        trade.entry_price_usd,
                        pnl_pct,
                    )
                    await self._execute_sell(trade, current_price, "closed_sl")
                    self._daily_loss += abs(trade.position_usd * pnl_pct / 100)

                else:
                    logger.info(
                        "HOLD: %s price=$%.10f pnl=%+.1f%% peak=$%.10f drawdown=%.1f%%",
                        trade.token_symbol,
                        current_price,
                        pnl_pct,
                        trade.highest_price_usd,
                        drawdown_from_peak,
                    )
            except Exception as exc:
                logger.warning("Error checking position %s: %s", trade.token_symbol, exc)

    async def _execute_buy(self, token: TokenInfo, analysis: AnalysisResult) -> bool:
        amount_usd = min(
            self.config.trading.max_position_usd,
            self.config.trading.total_budget_usd - self.portfolio.open_positions_value,
        )
        if amount_usd < 1.0:
            logger.info("Insufficient budget for new position")
            return False

        logger.info(
            "BUY SIGNAL: %s (score=%.2f, confidence=%.2f) — investing $%.2f",
            token.symbol,
            analysis.score,
            analysis.confidence,
            amount_usd,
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

        trade = Trade(
            token_address=token.address,
            token_symbol=token.symbol,
            entry_price_usd=token.price_usd,
            amount_tokens=amount_usd / token.price_usd if token.price_usd > 0 else 0,
            position_usd=amount_usd,
            entry_tx=tx_sig,
            timestamp=datetime.now(timezone.utc).isoformat(),
            sentiment_score=analysis.score,
            analysis_summary=analysis.reasoning[:200],
            highest_price_usd=token.price_usd,
        )
        self.portfolio.add_trade(trade)
        self.portfolio.save(self.config.db_path)
        self._last_trade_time = asyncio.get_event_loop().time()

        logger.info(
            "BOUGHT %s: $%.2f at $%.10f — TX: %s",
            token.symbol,
            amount_usd,
            token.price_usd,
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
            result = await self.trader.sell_token(trade.token_address, trade.amount_tokens)
            if not result.success:
                logger.error("Sell failed for %s: %s", trade.token_symbol, result.error)
                if self.notifier:
                    await self.notifier.notify_admin_error(
                        f"Продажа {trade.token_symbol} не удалась: {result.error}"
                    )
                return
            tx_sig = result.tx_signature

        closed = self.portfolio.close_trade(trade.token_address, current_price, tx_sig, reason)
        if closed:
            self.portfolio.save(self.config.db_path)
            logger.info(
                "SOLD %s: P&L $%.4f (%s) — TX: %s",
                trade.token_symbol,
                closed.pnl_usd,
                reason,
                tx_sig[:20] if len(tx_sig) > 20 else tx_sig,
            )
            await self._notify_sell_signal(trade, current_price, closed.pnl_usd, reason)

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
            if trade.entry_price_usd > 0
            else 0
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
        logger.info("Portfolio: %d total trades, %d open positions",
                     len(self.portfolio.trades), len(self.portfolio.open_trades))
        logger.info("Open positions value: $%.2f", self.portfolio.open_positions_value)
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
