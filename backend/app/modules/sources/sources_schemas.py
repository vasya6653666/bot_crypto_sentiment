"""
Схемы домена sources.

Источники данных бота: их статус, история пингов, активная проба и
ежедневная статистика использования (например токены/стоимость AI).
"""

from __future__ import annotations

from datetime import datetime

from app.shared.shared_base_schema import SharedBaseSchema


# ───────────── Сводка по источнику ─────────────

class SourceItemDto(SharedBaseSchema):
    """Карточка одного источника на экране «Источники»."""
    name: str
    enabled: bool
    status: str  # online | offline | disabled | unknown
    last_ok_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error: str | None = None
    last_latency_ms: int | None = None
    success_rate_15m: float | None = None  # 0..1
    pings_total_15m: int = 0
    pings_failed_15m: int = 0


# ───────────── История пингов (для sparkline'а) ─────────────

class SourcePingPointDto(SharedBaseSchema):
    timestamp: datetime
    is_ok: bool
    latency_ms: int | None = None
    status_code: int | None = None
    error_message: str | None = None


class SourcePingsResponse(SharedBaseSchema):
    items: list[SourcePingPointDto]
    """Старший к младшему, готов для отрисовки слева-направо после reverse()."""


# ───────────── Принудительная проба ─────────────

class SourceProbeResponse(SharedBaseSchema):
    name: str
    is_ok: bool
    latency_ms: int | None = None
    status_code: int | None = None
    error_message: str | None = None
    checked_at: datetime


# ───────────── Использование AI ─────────────

class AiUsageDayDto(SharedBaseSchema):
    day: str  # YYYY-MM-DD
    requests_total: int
    requests_failed: int
    tokens_consumed: int | None = None
    cost_usd: float | None = None


class AiUsageResponse(SharedBaseSchema):
    """Сводка по AI-прокси за последние N дней + total за период."""
    days: list[AiUsageDayDto]
    requests_total: int
    requests_failed: int
    tokens_consumed: int
    cost_usd: float
