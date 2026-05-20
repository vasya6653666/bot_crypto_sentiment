"""
Бизнес-логика домена settings.

Один сервис, шесть категорий: strategy / ai / sources / notifier / solana / system,
плюс работа с системным промптом и применение изменений.

Источник правды для большинства полей — `config.yaml` бота. История промпта
живёт в `settings_ai_prompt_versions`. Снимки конфига — `settings_config_versions`.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_event_bus import CHANNELS, EventBus
from app.core.core_security import mask_secret
from app.integrations.integration_telegram_api import TelegramApi
from app.modules.settings.settings_exceptions import (
    ConfigYamlNotFoundError,
    PromptVersionNotFoundError,
)
from app.modules.settings.settings_repository import SettingsRepository
from app.modules.settings.settings_schemas import (
    AiPromptDto,
    AiPromptUpdate,
    AiSettings,
    AiSettingsUpdate,
    NotifierSettings,
    NotifierTestRequest,
    NotifierTestResponse,
    NotifierUpdate,
    PumpfunSettings,
    RedditSettings,
    SettingsApplyRequest,
    SettingsApplyResponse,
    SolanaSettings,
    SolanaUpdate,
    SourcesSettings,
    SourcesUpdate,
    StrategySettings,
    SystemSettings,
    SystemUpdate,
    TelegramScraperSettings,
)
from app.modules.settings.settings_yaml_sync import YamlConfigStore, merge_partial

# Поля, при изменении которых требуется перезапуск бота.
# Остальное бот может перечитать «на лету», подписавшись на events:config.
_RESTART_REQUIRED_KEYS = {
    "telegram",  # session, api_id, api_hash
    "solana.private_key",
    "solana.rpc_url",
    "analyzer.base_url",
    "analyzer.anthropic_api_key",
    "analyzer.model",
    "notifier.bot_token",
}


class SettingsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SettingsRepository(session)
        self.yaml = YamlConfigStore()
        self.event_bus = EventBus()

    # ============================================================
    # СТРАТЕГИЯ
    # ============================================================

    def get_strategy(self) -> StrategySettings:
        cfg = self._load()
        trading = cfg.get("trading") or {}
        dex = cfg.get("dexscreener") or {}
        return StrategySettings(
            max_position_usd=float(trading.get("max_position_usd", 0)),
            total_budget_usd=float(trading.get("total_budget_usd", 0)),
            take_profit_multiplier=float(trading.get("take_profit_multiplier", 2.5)),
            stop_loss_percent=float(trading.get("stop_loss_percent", 35.0)),
            max_concurrent_positions=int(trading.get("max_concurrent_positions", 3)),
            daily_loss_limit_usd=float(trading.get("daily_loss_limit_usd", 0)),
            cooldown_seconds=int(trading.get("cooldown_seconds", 0)),
            slippage_bps=int(trading.get("slippage_bps", 800)),
            min_liquidity_usd=float(dex.get("min_liquidity_usd", 0)),
            min_volume_24h_usd=float(dex.get("min_volume_24h_usd", 0)),
            max_token_age_hours=float(dex.get("max_token_age_hours", 0.75)),
            min_buy_sell_ratio=float(dex.get("min_buy_sell_ratio", 1.2)),
            min_holders=int(dex.get("min_holders", 0)),
            scan_interval_seconds=int(cfg.get("scan_interval_seconds", 30)),
        )

    def update_strategy(self, payload: StrategySettings) -> StrategySettings:
        def mutator(cfg: dict[str, Any]):
            cfg.setdefault("trading", {}).update(
                max_position_usd=payload.max_position_usd,
                total_budget_usd=payload.total_budget_usd,
                take_profit_multiplier=payload.take_profit_multiplier,
                stop_loss_percent=payload.stop_loss_percent,
                max_concurrent_positions=payload.max_concurrent_positions,
                daily_loss_limit_usd=payload.daily_loss_limit_usd,
                cooldown_seconds=payload.cooldown_seconds,
                slippage_bps=payload.slippage_bps,
            )
            cfg.setdefault("dexscreener", {}).update(
                min_liquidity_usd=payload.min_liquidity_usd,
                min_volume_24h_usd=payload.min_volume_24h_usd,
                max_token_age_hours=payload.max_token_age_hours,
                min_buy_sell_ratio=payload.min_buy_sell_ratio,
                min_holders=payload.min_holders,
            )
            cfg["scan_interval_seconds"] = payload.scan_interval_seconds
            return cfg

        self.yaml.update(mutator)
        return self.get_strategy()

    # ============================================================
    # AI
    # ============================================================

    def get_ai(self) -> AiSettings:
        cfg = self._load()
        analyzer = cfg.get("analyzer") or {}
        api_key = analyzer.get("anthropic_api_key") or ""
        return AiSettings(
            base_url=analyzer.get("base_url") or None,
            model=analyzer.get("model", ""),
            max_tokens=int(analyzer.get("max_tokens", 1024)),
            min_score_to_buy=float(analyzer.get("min_score_to_buy", 0.72)),
            min_confidence=float(analyzer.get("min_confidence", 0.65)),
            max_scam_probability=float(analyzer.get("max_scam_probability", 0.45)),
            block_extreme_risk=bool(analyzer.get("block_extreme_risk", True)),
            api_key_set=bool(api_key),
            api_key_masked=mask_secret(api_key) if api_key else None,
        )

    def update_ai(self, payload: AiSettingsUpdate) -> AiSettings:
        update = payload.model_dump(exclude_unset=True)
        api_key = update.pop("api_key", None)

        def mutator(cfg: dict[str, Any]):
            analyzer = cfg.setdefault("analyzer", {})
            for key, value in update.items():
                if value is not None or key == "base_url":  # base_url можно сбросить пустой строкой
                    analyzer[key] = value
            if api_key is not None:
                analyzer["anthropic_api_key"] = api_key
            return cfg

        self.yaml.update(mutator)
        return self.get_ai()

    # ============================================================
    # ИСТОЧНИКИ
    # ============================================================

    def get_sources(self) -> SourcesSettings:
        cfg = self._load()
        tg = cfg.get("telegram") or {}
        rd = cfg.get("reddit") or {}
        pf = cfg.get("pumpfun") or {}

        api_hash = tg.get("api_hash") or ""
        rd_secret = rd.get("client_secret") or ""

        return SourcesSettings(
            telegram=TelegramScraperSettings(
                enabled=bool(tg.get("api_id")) and bool(api_hash),
                api_id=int(tg["api_id"]) if tg.get("api_id") else None,
                api_hash_set=bool(api_hash),
                session_name=tg.get("session_name"),
                channels=list(tg.get("channels") or []),
            ),
            reddit=RedditSettings(
                enabled=bool(rd.get("enabled", False)),
                client_id=rd.get("client_id") or None,
                client_secret_set=bool(rd_secret),
                subreddits=list(rd.get("subreddits") or []),
                limit_per_subreddit=int(rd.get("limit_per_subreddit", 25)),
            ),
            pumpfun=PumpfunSettings(
                enabled=bool(pf.get("enabled", False)),
                min_market_cap_usd=float(pf.get("min_market_cap_usd", 0)),
                max_age_hours=float(pf.get("max_age_hours", 0.75)),
                limit=int(pf.get("limit", 50)),
            ),
        )

    def update_sources(self, payload: SourcesUpdate) -> SourcesSettings:
        partial: dict[str, Any] = {}
        if payload.telegram is not None:
            tg = payload.telegram.model_dump(exclude_unset=True)
            partial["telegram"] = tg
        if payload.reddit is not None:
            partial["reddit"] = payload.reddit.model_dump(exclude_unset=True)
        if payload.pumpfun is not None:
            partial["pumpfun"] = payload.pumpfun.model_dump(exclude_unset=True)

        def mutator(cfg: dict[str, Any]):
            return merge_partial(cfg, partial)

        self.yaml.update(mutator)
        return self.get_sources()

    # ============================================================
    # NOTIFIER
    # ============================================================

    def get_notifier(self) -> NotifierSettings:
        cfg = self._load()
        n = cfg.get("notifier") or {}
        token = n.get("bot_token") or ""
        admin = n.get("admin_chat_id")
        return NotifierSettings(
            enabled=bool(n.get("enabled", True)),
            bot_token_set=bool(token),
            bot_token_masked=mask_secret(token) if token else None,
            admin_chat_id=int(admin) if admin else None,
        )

    def update_notifier(self, payload: NotifierUpdate) -> NotifierSettings:
        update = payload.model_dump(exclude_unset=True)

        def mutator(cfg: dict[str, Any]):
            n = cfg.setdefault("notifier", {})
            for k, v in update.items():
                if v is None and k == "admin_chat_id":
                    n.pop(k, None)
                    continue
                if k == "bot_token" and not v:
                    continue
                n[k] = v
            return cfg

        self.yaml.update(mutator)
        return self.get_notifier()

    async def test_notifier(self, payload: NotifierTestRequest) -> NotifierTestResponse:
        api = TelegramApi()
        result = await api.send_message(
            chat_id=payload.chat_id,
            text=payload.text or "✅ Проверка из панели управления",
        )
        return NotifierTestResponse(
            ok=result.ok,
            error_code=result.error_code,
            error_message=result.error_message,
        )

    # ============================================================
    # SOLANA
    # ============================================================

    def get_solana(self) -> SolanaSettings:
        cfg = self._load()
        s = cfg.get("solana") or {}
        pk = s.get("private_key") or ""
        return SolanaSettings(
            rpc_url=s.get("rpc_url", ""),
            usdc_mint=s.get("usdc_mint", ""),
            sol_mint=s.get("sol_mint", ""),
            private_key_set=bool(pk),
            private_key_masked=mask_secret(pk) if pk else None,
        )

    def update_solana(self, payload: SolanaUpdate) -> SolanaSettings:
        update = payload.model_dump(exclude_unset=True)

        def mutator(cfg: dict[str, Any]):
            s = cfg.setdefault("solana", {})
            for k, v in update.items():
                if k == "private_key" and not v:
                    continue
                s[k] = v
            return cfg

        self.yaml.update(mutator)
        return self.get_solana()

    # ============================================================
    # SYSTEM
    # ============================================================

    def get_system(self) -> SystemSettings:
        cfg = self._load()
        return SystemSettings(
            log_level=str(cfg.get("log_level", "INFO")).upper(),
            scan_interval_seconds=int(cfg.get("scan_interval_seconds", 30)),
        )

    def update_system(self, payload: SystemUpdate) -> SystemSettings:
        update = payload.model_dump(exclude_unset=True)
        if "log_level" in update and update["log_level"]:
            update["log_level"] = str(update["log_level"]).upper()

        def mutator(cfg: dict[str, Any]):
            for k, v in update.items():
                cfg[k] = v
            return cfg

        self.yaml.update(mutator)
        return self.get_system()

    # ============================================================
    # ПРОМПТ
    # ============================================================

    async def get_prompt(self) -> AiPromptDto:
        active = await self.repo.get_active_prompt()
        if active:
            return AiPromptDto(
                version_id=active.id,
                version_number=active.version_number,
                system_prompt=active.system_prompt,
                user_prompt_template=active.user_prompt_template,
                model_name=active.model_name,
                is_active=True,
                created_at=active.created_at,
            )
        # если в БД пусто — пытаемся прочитать промпт из кода бота (sentiment.py)
        return AiPromptDto(
            version_id=None,
            version_number=None,
            system_prompt=_read_default_system_prompt(),
            user_prompt_template=None,
            model_name=self.get_ai().model,
            is_active=False,
        )

    async def list_prompts(self) -> list[AiPromptDto]:
        items = await self.repo.list_prompts(limit=100)
        return [
            AiPromptDto(
                version_id=p.id,
                version_number=p.version_number,
                system_prompt=p.system_prompt,
                user_prompt_template=p.user_prompt_template,
                model_name=p.model_name,
                is_active=p.is_active,
                created_at=p.created_at,
            )
            for p in items
        ]

    async def update_prompt(
        self,
        payload: AiPromptUpdate,
        *,
        user_id: uuid.UUID | None,
    ) -> AiPromptDto:
        model_name = payload.model_name or self.get_ai().model
        v = await self.repo.add_prompt_version(
            system_prompt=payload.system_prompt,
            user_prompt_template=payload.user_prompt_template or "",
            model_name=model_name,
            created_by_user_id=user_id,
        )
        await self.session.commit()
        return AiPromptDto(
            version_id=v.id,
            version_number=v.version_number,
            system_prompt=v.system_prompt,
            user_prompt_template=v.user_prompt_template,
            model_name=v.model_name,
            is_active=True,
            created_at=v.created_at,
        )

    async def rollback_prompt(self, version_id: uuid.UUID) -> AiPromptDto:
        target = await self.repo.activate_prompt(version_id)
        if not target:
            raise PromptVersionNotFoundError()
        await self.session.commit()
        return AiPromptDto(
            version_id=target.id,
            version_number=target.version_number,
            system_prompt=target.system_prompt,
            user_prompt_template=target.user_prompt_template,
            model_name=target.model_name,
            is_active=True,
            created_at=target.created_at,
        )

    # ============================================================
    # APPLY
    # ============================================================

    async def apply(
        self,
        payload: SettingsApplyRequest,
        *,
        user_id: uuid.UUID | None,
    ) -> SettingsApplyResponse:
        snapshot = self._load()
        version = await self.repo.add_config_version(
            snapshot=snapshot,
            comment=payload.comment,
            applied_by_user_id=user_id,
        )
        await self.session.commit()

        await self.event_bus.publish(
            CHANNELS.CONFIG,
            "applied",
            {"version": version.version_number, "ts": datetime.utcnow().isoformat()},
        )

        return SettingsApplyResponse(
            version_number=version.version_number,
            needs_restart=False,
            restarted=False,
        )

    # ============================================================
    # Helpers
    # ============================================================

    def _load(self) -> dict[str, Any]:
        if not self.yaml.exists():
            raise ConfigYamlNotFoundError()
        return self.yaml.load()


# ───────────── Дефолтный промпт (fallback) ─────────────

def _read_default_system_prompt() -> str:
    """Достаём промпт из кода бота, если в БД ещё нет ни одной версии."""
    try:
        path = "/home/crypto_bot/src/analyzer/sentiment.py"
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        marker = "SYSTEM_PROMPT"
        idx = src.find(marker)
        if idx < 0:
            return ""
        # ищем тройные кавычки после маркера
        triple = src.find('"""', idx)
        if triple < 0:
            return ""
        end = src.find('"""', triple + 3)
        if end < 0:
            return ""
        return src[triple + 3: end].strip()
    except Exception:
        return ""
