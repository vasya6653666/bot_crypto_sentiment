"""
Сервис health-проверок. Без БД-зависимости — все проверки независимые.
"""

from __future__ import annotations

import time

from app.core.core_database import get_engine
from app.core.core_redis import get_redis
from app.modules.health.health_schemas import HealthComponentDto, HealthReadyDto


class HealthService:
    """Контракт: каждая проверка — отдельный метод, возвращает HealthComponentDto."""

    async def check_db(self) -> HealthComponentDto:
        """Пингуем БД через простой SELECT 1."""
        started = time.perf_counter()
        try:
            engine = get_engine()
            async with engine.begin() as conn:
                await conn.exec_driver_sql("SELECT 1")
            elapsed = int((time.perf_counter() - started) * 1000)
            return HealthComponentDto(name="db", status="ok", latency_ms=elapsed)
        except Exception as exc:
            elapsed = int((time.perf_counter() - started) * 1000)
            return HealthComponentDto(name="db", status="fail", latency_ms=elapsed, error=str(exc))

    async def check_redis(self) -> HealthComponentDto:
        """Пингуем Redis."""
        started = time.perf_counter()
        try:
            await get_redis().ping()
            elapsed = int((time.perf_counter() - started) * 1000)
            return HealthComponentDto(name="redis", status="ok", latency_ms=elapsed)
        except Exception as exc:
            elapsed = int((time.perf_counter() - started) * 1000)
            return HealthComponentDto(name="redis", status="fail", latency_ms=elapsed, error=str(exc))

    async def get_ready(self) -> HealthReadyDto:
        """Сводка по компонентам. status=degraded если хоть один fail."""
        components = [
            await self.check_db(),
            await self.check_redis(),
        ]
        overall = "ok" if all(c.status == "ok" for c in components) else "degraded"
        return HealthReadyDto(status=overall, components=components)
