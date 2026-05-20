"""
Схемы домена health.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthComponentDto(BaseModel):
    """Один компонент инфраструктуры в health-отчёте."""

    name: str = Field(..., description="Имя компонента: db, redis, bot, config")
    status: Literal["ok", "fail", "skipped"] = Field(..., description="Состояние")
    latency_ms: int | None = Field(None, alias="latencyMs")
    error: str | None = None

    class Config:
        populate_by_name = True


class HealthLiveDto(BaseModel):
    """Лёгкий ответ /health/live: процесс жив."""

    status: Literal["ok"] = "ok"


class HealthReadyDto(BaseModel):
    """Развёрнутый ответ /health/ready: готовность принимать трафик."""

    status: Literal["ok", "degraded"]
    components: list[HealthComponentDto]
