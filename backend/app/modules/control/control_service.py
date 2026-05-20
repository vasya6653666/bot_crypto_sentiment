"""
Бизнес-логика домена control: старт/стоп/рестарт бота, git status, health-check.

Безопасность:
- Команды через sudo, белый список — в /etc/sudoers.d/crypto-api.
- Защита от двойного запуска: redis-lock на 30 сек.
- Каждое действие логируется в `control_service_actions` и в audit.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_engine
from app.core.core_event_bus import EventBus
from app.core.core_redis import get_redis
from app.integrations.integration_systemd import SystemdControl
from app.modules.control.control_exceptions import (
    ServiceCommandFailedError,
    ServiceLockedError,
)
from app.modules.control.control_models import ServiceActionLog
from app.modules.control.control_schemas import (
    GitStatusDto,
    HealthCheckItem,
    HealthCheckResponse,
    ServiceActionLogDto,
    ServiceActionResponse,
    ServiceStatusDto,
)
from app.settings_app import get_settings
from app.shared.shared_enums import ServiceAction, ServiceActionResult

_LOCK_TTL_SEC = 30


class ControlService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.systemd = SystemdControl(unit=self.settings.bot_service_name)
        self.event_bus = EventBus()

    # ───────────── Статус ─────────────

    async def get_status(self) -> ServiceStatusDto:
        active_state = (await self.systemd.show_property("ActiveState")) or "unknown"
        main_pid_str = await self.systemd.show_property("MainPID")
        started_at_str = await self.systemd.show_property("ExecMainStartTimestamp")

        main_pid = int(main_pid_str) if main_pid_str and main_pid_str.isdigit() and int(main_pid_str) > 0 else None
        started_at = self._parse_systemd_timestamp(started_at_str)
        uptime_seconds = (
            int((datetime.now(tz=timezone.utc) - started_at).total_seconds())
            if started_at and active_state == "active"
            else None
        )

        git = await self._git_status_short()

        return ServiceStatusDto(
            state=active_state,
            is_active=active_state == "active",
            main_pid=main_pid,
            started_at=started_at,
            uptime_seconds=uptime_seconds,
            git_branch=git.branch,
            git_commit=git.commit,
        )

    async def get_health(self) -> HealthCheckResponse:
        items: list[HealthCheckItem] = []

        # 1. Бот живой
        bot_ok = await self.systemd.is_active()
        items.append(HealthCheckItem(name="Бот", ok=bot_ok,
                                     detail=None if bot_ok else "не active"))

        # 2. БД
        try:
            engine = get_engine()
            async with engine.begin() as conn:
                await conn.exec_driver_sql("SELECT 1")
            items.append(HealthCheckItem(name="База данных", ok=True))
        except Exception as exc:
            items.append(HealthCheckItem(name="База данных", ok=False, detail=str(exc)[:200]))

        # 3. Redis
        try:
            await get_redis().ping()
            items.append(HealthCheckItem(name="Redis", ok=True))
        except Exception as exc:
            items.append(HealthCheckItem(name="Redis", ok=False, detail=str(exc)[:200]))

        # 4. Конфиг бота
        cfg_path = self.settings.bot_config_yaml
        items.append(HealthCheckItem(
            name="config.yaml",
            ok=os.path.isfile(cfg_path),
            detail=None if os.path.isfile(cfg_path) else f"нет файла: {cfg_path}",
        ))

        return HealthCheckResponse(
            overall_ok=all(i.ok for i in items),
            items=items,
        )

    # ───────────── Действия ─────────────

    async def start(self, *, user_id: uuid.UUID | None) -> ServiceActionResponse:
        return await self._run_action(ServiceAction.START, user_id, self.systemd.start)

    async def stop(self, *, user_id: uuid.UUID | None) -> ServiceActionResponse:
        return await self._run_action(ServiceAction.STOP, user_id, self.systemd.stop)

    async def restart(self, *, user_id: uuid.UUID | None) -> ServiceActionResponse:
        return await self._run_action(ServiceAction.RESTART, user_id, self.systemd.restart)

    async def git_pull(self, *, user_id: uuid.UUID | None) -> ServiceActionResponse:
        async def _run():
            from app.integrations.integration_systemd import CommandResult, SystemdControl as _S
            return await _S._run([  # noqa: SLF001 — переиспользуем helper
                "git", "-C", self.settings.bot_project_root, "pull", "--ff-only",
            ])

        return await self._run_action(ServiceAction.GIT_PULL, user_id, _run)

    async def list_actions(self, limit: int = 50) -> list[ServiceActionLogDto]:
        stmt = (
            select(ServiceActionLog)
            .order_by(desc(ServiceActionLog.created_at))
            .limit(limit)
        )
        items = (await self.session.scalars(stmt)).all()
        return [
            ServiceActionLogDto(
                id=i.id,
                action=i.action,
                initiated_by_user_id=i.initiated_by_user_id,
                result=i.result,
                output=i.output,
                duration_ms=i.duration_ms,
                created_at=i.created_at,
            )
            for i in items
        ]

    # ───────────── git ─────────────

    async def get_git_status(self) -> GitStatusDto:
        return await self._git_status_short()

    async def _git_status_short(self) -> GitStatusDto:
        from app.integrations.integration_systemd import SystemdControl as _S
        repo = self.settings.bot_project_root
        branch = (await _S._run(["git", "-C", repo, "rev-parse", "--abbrev-ref", "HEAD"])).stdout.strip() or None
        commit = (await _S._run(["git", "-C", repo, "rev-parse", "--short", "HEAD"])).stdout.strip() or None
        dirty_rc = await _S._run(["git", "-C", repo, "status", "--porcelain"])
        dirty = bool(dirty_rc.stdout.strip())
        return GitStatusDto(branch=branch, commit=commit, dirty=dirty)

    # ───────────── Helpers ─────────────

    async def _run_action(
        self,
        action: ServiceAction,
        user_id: uuid.UUID | None,
        runner,  # callable returning CommandResult
    ) -> ServiceActionResponse:
        await self._acquire_lock(action.value)
        try:
            cmd_result = await runner()
            result = ServiceActionResult.SUCCESS if cmd_result.success else ServiceActionResult.FAILURE
            output = (cmd_result.stdout + cmd_result.stderr).strip()
            output = output[:8000] if output else None

            log = ServiceActionLog(
                action=action.value,
                initiated_by_user_id=user_id,
                result=result.value,
                output=output,
                duration_ms=cmd_result.duration_ms,
            )
            self.session.add(log)
            await self.session.commit()

            await self.event_bus.publish(
                "events:bot",
                "control",
                {"action": action.value, "result": result.value, "userId": str(user_id) if user_id else None},
            )

            if not cmd_result.success:
                raise ServiceCommandFailedError(message=output or "пустой вывод")

            return ServiceActionResponse(
                action=action,
                result=result,
                output=output,
                duration_ms=cmd_result.duration_ms,
            )
        finally:
            await self._release_lock(action.value)

    async def _acquire_lock(self, key: str) -> None:
        redis = get_redis()
        ok = await redis.set(f"lock:control:{key}", "1", ex=_LOCK_TTL_SEC, nx=True)
        if not ok:
            raise ServiceLockedError()

    async def _release_lock(self, key: str) -> None:
        try:
            await get_redis().delete(f"lock:control:{key}")
        except Exception:
            pass

    @staticmethod
    def _parse_systemd_timestamp(raw: str | None) -> datetime | None:
        """systemd выдаёт timestamp в формате 'Tue 2026-05-19 16:32:21 UTC' либо '0' если не задан."""
        if not raw or raw == "0" or raw == "n/a":
            return None
        try:
            # пробуем известный формат
            from datetime import datetime as _dt
            for fmt in ("%a %Y-%m-%d %H:%M:%S %Z", "%Y-%m-%d %H:%M:%S %Z"):
                try:
                    return _dt.strptime(raw, fmt).replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
        except Exception:
            return None
        return None
