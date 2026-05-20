"""
Бизнес-логика домена sources.

Список источников + история пингов + принудительная проба + сводка использования AI.

Источник «enabled» определяем по наличию настроек в config.yaml бота:
    - dexscreener / pumpfun / reddit — всегда enabled (флагов в YAML нет)
    - telegram_parser — `telegram_parser.enabled`
    - ai_proxy — `analyzer.base_url` задан
    - solana_rpc — `solana.rpc_url` задан

Это нужно, чтобы UI не подсвечивал «offline» там, где источник просто
не включён в конфигурации.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sources.sources_models import SourceHealthPing
from app.modules.sources.sources_probes import probe_source
from app.modules.sources.sources_repository import SourcesRepository
from app.modules.sources.sources_schemas import (
    AiUsageDayDto,
    AiUsageResponse,
    SourceItemDto,
    SourcePingPointDto,
    SourcePingsResponse,
    SourceProbeResponse,
)
from app.shared.shared_enums import SourceName

_WINDOW_MINUTES = 15
_FRESH_OK_MINUTES = 10  # если последний OK старше 10 мин — считаем offline


class SourcesService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SourcesRepository(session)

    # ───────────── Список ─────────────

    async def list_sources(self) -> list[SourceItemDto]:
        enabled_map = self._enabled_flags()
        result: list[SourceItemDto] = []
        window_start = datetime.now(tz=timezone.utc) - timedelta(minutes=_WINDOW_MINUTES)

        for src in SourceName:
            name = src.value
            enabled = enabled_map.get(name, True)

            last = await self.repo.get_last_ping(name)
            last_ok = await self.repo.get_last_ok_ping(name)
            last_err = await self.repo.get_last_error_ping(name)
            total, failed = await self.repo.count_pings_window(name, since=window_start)

            status = self._compute_status(enabled, last, last_ok)
            success_rate = (1 - failed / total) if total else None

            result.append(
                SourceItemDto(
                    name=name,
                    enabled=enabled,
                    status=status,
                    last_ok_at=last_ok.created_at if last_ok else None,
                    last_error_at=last_err.created_at if last_err else None,
                    last_error=last_err.error_message if last_err else None,
                    last_latency_ms=last_ok.latency_ms if last_ok else None,
                    success_rate_15m=round(success_rate, 3) if success_rate is not None else None,
                    pings_total_15m=total,
                    pings_failed_15m=failed,
                )
            )
        return result

    # ───────────── История пингов ─────────────

    async def list_pings(
        self,
        name: str,
        *,
        since: datetime | None,
        limit: int,
    ) -> SourcePingsResponse:
        items = await self.repo.list_pings(name, since=since, limit=limit)
        return SourcePingsResponse(
            items=[
                SourcePingPointDto(
                    timestamp=p.created_at,
                    is_ok=p.is_ok,
                    latency_ms=p.latency_ms,
                    status_code=p.status_code,
                    error_message=p.error_message,
                )
                for p in items
            ]
        )

    # ───────────── Проба ─────────────

    async def probe(self, name: str) -> SourceProbeResponse:
        result = await probe_source(name)
        ping = await self.repo.add_ping(
            source_name=name,
            is_ok=result.is_ok,
            latency_ms=result.latency_ms,
            status_code=result.status_code,
            error_message=result.error_message,
        )
        await self.session.commit()
        return SourceProbeResponse(
            name=name,
            is_ok=ping.is_ok,
            latency_ms=ping.latency_ms,
            status_code=ping.status_code,
            error_message=ping.error_message,
            checked_at=ping.created_at,
        )

    # ───────────── Использование AI ─────────────

    async def get_ai_usage(self, *, days: int = 7) -> AiUsageResponse:
        items = await self.repo.list_usage(SourceName.AI_PROXY.value, days=days)

        days_dto = [
            AiUsageDayDto(
                day=u.day.isoformat(),
                requests_total=u.requests_total,
                requests_failed=u.requests_failed,
                tokens_consumed=u.tokens_consumed,
                cost_usd=float(u.cost_usd) if u.cost_usd is not None else None,
            )
            for u in items
        ]
        total_req = sum(u.requests_total for u in items)
        total_failed = sum(u.requests_failed for u in items)
        total_tokens = sum((u.tokens_consumed or 0) for u in items)
        total_cost = float(sum((u.cost_usd or 0) for u in items))

        return AiUsageResponse(
            days=days_dto,
            requests_total=total_req,
            requests_failed=total_failed,
            tokens_consumed=total_tokens,
            cost_usd=round(total_cost, 4),
        )

    # ───────────── Helpers ─────────────

    @staticmethod
    def _compute_status(
        enabled: bool,
        last: SourceHealthPing | None,
        last_ok: SourceHealthPing | None,
    ) -> str:
        if not enabled:
            return "disabled"
        if last is None:
            return "unknown"
        cutoff = datetime.now(tz=timezone.utc) - timedelta(minutes=_FRESH_OK_MINUTES)
        if last_ok and last_ok.created_at >= cutoff:
            return "online"
        return "offline"

    @staticmethod
    def _enabled_flags() -> dict[str, bool]:
        """Достаёт enabled-флаги из config.yaml бота. Без падений — всё опционально."""
        try:
            import yaml
            from app.settings_app import get_settings
            with open(get_settings().bot_config_yaml, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        except Exception:
            cfg = {}

        return {
            SourceName.DEXSCREENER.value: True,
            SourceName.PUMPFUN.value: bool((cfg.get("pumpfun") or {}).get("enabled", False)),
            SourceName.REDDIT.value: bool((cfg.get("reddit") or {}).get("enabled", True)),
            SourceName.TELEGRAM_PARSER.value: bool(
                (cfg.get("telegram_parser") or cfg.get("telegram_scraper") or {}).get("enabled", False)
            ),
            SourceName.AI_PROXY.value: bool((cfg.get("analyzer") or {}).get("base_url")),
            SourceName.SOLANA_RPC.value: bool((cfg.get("solana") or {}).get("rpc_url")),
        }
