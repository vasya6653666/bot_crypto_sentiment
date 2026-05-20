"""
Обёртка над systemctl и journalctl. Используется доменами control и logs.

Безопасность: для start/stop/restart используется sudo — список разрешённых
команд ограничен в /etc/sudoers.d/crypto-api. Никаких произвольных команд
здесь не выполняется.
"""

from __future__ import annotations

import asyncio
import shutil
from dataclasses import dataclass


@dataclass(slots=True)
class CommandResult:
    success: bool
    stdout: str
    stderr: str
    duration_ms: int


class SystemdControl:
    """Безопасная обёртка для управления systemd-юнитами."""

    def __init__(self, unit: str, sudo: str | None = None) -> None:
        self.unit = unit
        self.sudo = sudo or shutil.which("sudo") or "/usr/bin/sudo"

    async def is_active(self) -> bool:
        """systemctl is-active — без sudo, всем доступно."""
        rc = await self._run(["systemctl", "is-active", self.unit])
        return rc.success and "active" in rc.stdout.lower()

    async def show_property(self, prop: str) -> str | None:
        """Достаёт одно свойство юнита (ActiveState, MainPID, ExecMainStartTimestamp)."""
        rc = await self._run([
            "systemctl", "show", self.unit, "-p", prop, "--value", "--no-pager"
        ])
        if not rc.success:
            return None
        return rc.stdout.strip() or None

    async def start(self) -> CommandResult:
        return await self._sudo(["systemctl", "start", self.unit])

    async def stop(self) -> CommandResult:
        return await self._sudo(["systemctl", "stop", self.unit])

    async def restart(self) -> CommandResult:
        return await self._sudo(["systemctl", "restart", self.unit])

    async def journal_lines(
        self,
        *,
        since: str | None = None,
        until: str | None = None,
        priority: str | None = None,
        grep: str | None = None,
        limit: int = 200,
        as_json: bool = True,
    ) -> str:
        """Чтение журнала. Возвращает сырой stdout (json-lines или plain)."""
        cmd = ["journalctl", "-u", self.unit, "--no-pager", f"-n{limit}"]
        if since:
            cmd.extend(["--since", since])
        if until:
            cmd.extend(["--until", until])
        if priority:
            cmd.extend(["-p", priority])
        if grep:
            cmd.extend(["-g", grep])
        if as_json:
            cmd.extend(["--output", "json"])
        rc = await self._sudo(cmd)
        return rc.stdout

    async def journal_follow(
        self,
        *,
        priority: str | None = None,
    ) -> asyncio.subprocess.Process:
        """Запускает journalctl -fu в режиме follow и возвращает процесс."""
        cmd = [self.sudo, "-n", "/bin/journalctl", "-fu", self.unit, "--output=json"]
        if priority:
            cmd.extend(["-p", priority])
        return await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )

    # ───────────── Внутренние ─────────────

    async def _sudo(self, args: list[str]) -> CommandResult:
        """Запуск через sudo. -n запрещает интерактивный ввод пароля."""
        return await self._run([self.sudo, "-n", *args])

    @staticmethod
    async def _run(cmd: list[str]) -> CommandResult:
        import time
        start = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        duration_ms = int((time.perf_counter() - start) * 1000)
        return CommandResult(
            success=proc.returncode == 0,
            stdout=out.decode("utf-8", errors="replace"),
            stderr=err.decode("utf-8", errors="replace"),
            duration_ms=duration_ms,
        )
