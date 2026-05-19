from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class TradingConfig:
    max_position_usd: float = 5.0
    total_budget_usd: float = 20.0
    take_profit_multiplier: float = 2.0
    stop_loss_percent: float = 30.0
    max_concurrent_positions: int = 4
    daily_loss_limit_usd: float = 10.0
    cooldown_seconds: int = 300
    slippage_bps: int = 500


@dataclass
class SolanaConfig:
    rpc_url: str = "https://api.mainnet-beta.solana.com"
    private_key: str = ""
    usdc_mint: str = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    sol_mint: str = "So11111111111111111111111111111111111111112"


@dataclass
class TelegramConfig:
    api_id: int = 0
    api_hash: str = ""
    channels: list[str] = field(default_factory=lambda: [
        "crypto_pumps",
        "WhalersClub",
        "sol_trending",
        "memecoin_signals",
    ])
    session_name: str = "sentiment_bot"


@dataclass
class AnalyzerConfig:
    anthropic_api_key: str = ""
    base_url: str = ""
    model: str = "claude-sonnet-4-20250514"
    min_score_to_buy: float = 0.72
    min_confidence: float = 0.65
    max_scam_probability: float = 0.45
    block_extreme_risk: bool = True
    max_tokens: int = 1024


@dataclass
class DexScreenerConfig:
    min_liquidity_usd: float = 5000.0
    min_volume_24h_usd: float = 10000.0
    max_token_age_hours: float = 0.75
    chain: str = "solana"
    min_buy_sell_ratio: float = 2.0
    min_holders: int = 50


@dataclass
class PumpfunConfig:
    enabled: bool = True
    min_market_cap_usd: float = 3000.0
    max_age_hours: float = 0.75
    limit: int = 50


@dataclass
class RedditConfig:
    enabled: bool = True
    client_id: str = ""
    client_secret: str = ""
    subreddits: list[str] = field(default_factory=lambda: [
        "CryptoMoonShots",
        "solana",
        "memecoin",
        "SolanaMemeCoins",
    ])
    limit_per_subreddit: int = 25


@dataclass
class NotifierConfig:
    bot_token: str = ""
    chat_id: str = ""
    admin_chat_id: str = ""
    enabled: bool = True


@dataclass
class BotConfig:
    trading: TradingConfig = field(default_factory=TradingConfig)
    solana: SolanaConfig = field(default_factory=SolanaConfig)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    analyzer: AnalyzerConfig = field(default_factory=AnalyzerConfig)
    dexscreener: DexScreenerConfig = field(default_factory=DexScreenerConfig)
    pumpfun: PumpfunConfig = field(default_factory=PumpfunConfig)
    reddit: RedditConfig = field(default_factory=RedditConfig)
    notifier: NotifierConfig = field(default_factory=NotifierConfig)
    scan_interval_seconds: int = 60
    log_level: str = "INFO"
    db_path: str = "data/trades.json"

    @classmethod
    def from_yaml(cls, path: str | Path) -> BotConfig:
        with open(path) as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}
        return cls._from_dict(raw)

    @classmethod
    def from_env_and_yaml(cls, path: str | Path) -> BotConfig:
        cfg = cls.from_yaml(path)
        cfg.solana.private_key = os.getenv("SOLANA_PRIVATE_KEY", cfg.solana.private_key)
        cfg.solana.rpc_url = os.getenv("SOLANA_RPC_URL", cfg.solana.rpc_url)
        cfg.analyzer.anthropic_api_key = os.getenv(
            "ANTHROPIC_API_KEY", cfg.analyzer.anthropic_api_key
        )
        cfg.analyzer.base_url = os.getenv(
            "ANTHROPIC_BASE_URL", cfg.analyzer.base_url
        )
        telegram_api_id = os.getenv("TELEGRAM_API_ID", "")
        if telegram_api_id:
            cfg.telegram.api_id = int(telegram_api_id)
        cfg.telegram.api_hash = os.getenv("TELEGRAM_API_HASH", cfg.telegram.api_hash)
        cfg.reddit.client_id = os.getenv("REDDIT_CLIENT_ID", cfg.reddit.client_id)
        cfg.reddit.client_secret = os.getenv(
            "REDDIT_CLIENT_SECRET", cfg.reddit.client_secret
        )
        cfg.notifier.bot_token = os.getenv(
            "TELEGRAM_BOT_TOKEN", cfg.notifier.bot_token
        )
        cfg.notifier.chat_id = os.getenv(
            "TELEGRAM_CHAT_ID", cfg.notifier.chat_id
        )
        cfg.notifier.admin_chat_id = os.getenv(
            "TELEGRAM_ADMIN_CHAT_ID", cfg.notifier.admin_chat_id
        )
        return cfg

    @classmethod
    def _from_dict(cls, raw: dict[str, Any]) -> BotConfig:
        trading = TradingConfig(**raw.get("trading", {}))
        solana = SolanaConfig(**raw.get("solana", {}))

        tg_raw = raw.get("telegram", {})
        telegram = TelegramConfig(**tg_raw)

        analyzer = AnalyzerConfig(**raw.get("analyzer", {}))
        dexscreener = DexScreenerConfig(**raw.get("dexscreener", {}))
        pumpfun = PumpfunConfig(**raw.get("pumpfun", {}))

        reddit_raw = raw.get("reddit", {})
        reddit = RedditConfig(**reddit_raw)

        notifier = NotifierConfig(**raw.get("notifier", {}))

        return cls(
            trading=trading,
            solana=solana,
            telegram=telegram,
            analyzer=analyzer,
            dexscreener=dexscreener,
            pumpfun=pumpfun,
            reddit=reddit,
            notifier=notifier,
            scan_interval_seconds=raw.get("scan_interval_seconds", 60),
            log_level=raw.get("log_level", "INFO"),
            db_path=raw.get("db_path", "data/trades.json"),
        )
