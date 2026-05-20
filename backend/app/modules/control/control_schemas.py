"""
Схемы домена control: статус сервиса, действия, журнал действий.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.shared.shared_base_schema import SharedBaseSchema
from app.shared.shared_enums import ServiceAction, ServiceActionResult


class ServiceStatusDto(SharedBaseSchema):
    """Текущее состояние systemd-юнита бота."""
    state: str  # active | inactive | activating | failed | unknown
    is_active: bool
    main_pid: int | None = None
    started_at: datetime | None = None
    uptime_seconds: int | None = None
    bot_version: str | None = None
    git_branch: str | None = None
    git_commit: str | None = None


class HealthCheckItem(SharedBaseSchema):
    name: str
    ok: bool
    detail: str | None = None


class HealthCheckResponse(SharedBaseSchema):
    overall_ok: bool
    items: list[HealthCheckItem]


class ServiceActionResponse(SharedBaseSchema):
    """Результат старт/стоп/рестарт."""
    action: ServiceAction
    result: ServiceActionResult
    output: str | None = None
    duration_ms: int | None = None


class ServiceActionLogDto(SharedBaseSchema):
    id: UUID
    action: ServiceAction
    initiated_by_user_id: UUID | None = None
    result: ServiceActionResult
    output: str | None = None
    duration_ms: int | None = None
    created_at: datetime


class GitStatusDto(SharedBaseSchema):
    branch: str | None = None
    commit: str | None = None
    dirty: bool = False
    upstream_ahead: int = 0
    upstream_behind: int = 0
