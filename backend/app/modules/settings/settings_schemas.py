"""
Схемы домена settings.

Каждая категория настроек — отдельная типизированная схема. Ответ /settings/all
возвращает все категории сразу, чтобы фронт мог одной загрузкой собрать страницу.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.shared.shared_base_schema import SharedBaseSchema

# ───────────── Стратегия ─────────────


class StrategySettings(SharedBaseSchema):
    """Категория `strategy` — фильтры обнаружения и риск-менеджмент."""
    # Trading
    max_position_usd: float = Field(ge=0)
    total_budget_usd: float = Field(ge=0)
    take_profit_multiplier: float = Field(ge=1.0, le=20.0)
    stop_loss_percent: float = Field(ge=1.0, le=99.0)
    max_concurrent_positions: int = Field(ge=1, le=20)
    daily_loss_limit_usd: float = Field(ge=0)
    cooldown_seconds: int = Field(ge=0, le=3600)
    slippage_bps: int = Field(ge=0, le=10_000)

    # DexScreener filters
    min_liquidity_usd: float = Field(ge=0)
    min_volume_24h_usd: float = Field(ge=0)
    max_token_age_hours: float = Field(gt=0, le=72)
    min_buy_sell_ratio: float = Field(ge=0)
    min_holders: int = Field(ge=0)

    # Общее
    scan_interval_seconds: int = Field(ge=5, le=600)


# ───────────── AI ─────────────


class AiSettings(SharedBaseSchema):
    """Категория `ai` — Claude и пороги решений."""
    base_url: str | None = None  # пустая строка означает дефолтный Anthropic
    model: str
    max_tokens: int = Field(ge=64, le=8192)
    min_score_to_buy: float = Field(ge=0.0, le=1.0)
    min_confidence: float = Field(ge=0.0, le=1.0)
    max_scam_probability: float = Field(ge=0.0, le=1.0)
    block_extreme_risk: bool
    api_key_set: bool
    """`true` если ключ задан (значение замаскировано)."""
    api_key_masked: str | None = None
    """Маска для отображения в UI: `sk-***...***74a3`."""


class AiSettingsUpdate(SharedBaseSchema):
    base_url: str | None = None
    model: str | None = None
    max_tokens: int | None = None
    min_score_to_buy: float | None = None
    min_confidence: float | None = None
    max_scam_probability: float | None = None
    block_extreme_risk: bool | None = None
    api_key: str | None = None
    """Если передано — устанавливается новый ключ (plain). Никогда не возвращается обратно."""


# ───────────── Источники ─────────────


class TelegramScraperSettings(SharedBaseSchema):
    enabled: bool
    api_id: int | None = None
    api_hash_set: bool
    session_name: str | None = None
    channels: list[str] = Field(default_factory=list)


class TelegramScraperUpdate(SharedBaseSchema):
    enabled: bool | None = None
    api_id: int | None = None
    api_hash: str | None = None
    session_name: str | None = None
    channels: list[str] | None = None


class RedditSettings(SharedBaseSchema):
    enabled: bool
    client_id: str | None = None
    client_secret_set: bool
    subreddits: list[str] = Field(default_factory=list)
    limit_per_subreddit: int


class RedditUpdate(SharedBaseSchema):
    enabled: bool | None = None
    client_id: str | None = None
    client_secret: str | None = None
    subreddits: list[str] | None = None
    limit_per_subreddit: int | None = None


class PumpfunSettings(SharedBaseSchema):
    enabled: bool
    min_market_cap_usd: float
    max_age_hours: float
    limit: int


class PumpfunUpdate(SharedBaseSchema):
    enabled: bool | None = None
    min_market_cap_usd: float | None = None
    max_age_hours: float | None = None
    limit: int | None = None


class SourcesSettings(SharedBaseSchema):
    telegram: TelegramScraperSettings
    reddit: RedditSettings
    pumpfun: PumpfunSettings


class SourcesUpdate(SharedBaseSchema):
    telegram: TelegramScraperUpdate | None = None
    reddit: RedditUpdate | None = None
    pumpfun: PumpfunUpdate | None = None


# ───────────── Notifier ─────────────


class NotifierSettings(SharedBaseSchema):
    enabled: bool
    bot_token_set: bool
    bot_token_masked: str | None = None
    admin_chat_id: int | None = None


class NotifierUpdate(SharedBaseSchema):
    enabled: bool | None = None
    bot_token: str | None = None
    admin_chat_id: int | None = None


class NotifierTestRequest(SharedBaseSchema):
    chat_id: int
    text: str | None = None


class NotifierTestResponse(SharedBaseSchema):
    ok: bool
    error_code: str | None = None
    error_message: str | None = None


# ───────────── Solana ─────────────


class SolanaSettings(SharedBaseSchema):
    rpc_url: str
    usdc_mint: str
    sol_mint: str
    private_key_set: bool
    private_key_masked: str | None = None
    """Маска приватного ключа для UI."""


class SolanaUpdate(SharedBaseSchema):
    rpc_url: str | None = None
    usdc_mint: str | None = None
    sol_mint: str | None = None
    private_key: str | None = None


# ───────────── System ─────────────


class SystemSettings(SharedBaseSchema):
    log_level: str
    scan_interval_seconds: int


class SystemUpdate(SharedBaseSchema):
    log_level: str | None = None
    scan_interval_seconds: int | None = None


# ───────────── Промпт ─────────────


class AiPromptDto(SharedBaseSchema):
    version_id: UUID | None = None
    version_number: int | None = None
    system_prompt: str
    user_prompt_template: str | None = None
    model_name: str | None = None
    is_active: bool
    created_at: datetime | None = None


class AiPromptUpdate(SharedBaseSchema):
    system_prompt: str = Field(min_length=10)
    user_prompt_template: str | None = None
    model_name: str | None = None


# ───────────── Apply ─────────────


class SettingsApplyRequest(SharedBaseSchema):
    comment: str | None = None
    restart_bot: bool = False


class SettingsApplyResponse(SharedBaseSchema):
    version_number: int
    needs_restart: bool
    restarted: bool
