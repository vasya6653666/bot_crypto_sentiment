"""
Чтение журналов сервисов через journalctl.

Парсим JSON-output (`--output=json`), маппим в LogEntryDto.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from app.integrations.integration_systemd import SystemdControl
from app.modules.logs.logs_schemas import LogEntryDto, LogsPageResponse
from app.settings_app import get_settings

# Соответствие приоритетов syslog → текстовый level
_PRIORITY_TO_LEVEL = {
    "0": "EMERG",
    "1": "ALERT",
    "2": "CRIT",
    "3": "ERROR",
    "4": "WARNING",
    "5": "NOTICE",
    "6": "INFO",
    "7": "DEBUG",
}

_ALLOWED_UNITS = {"bot", "api"}


def _resolve_unit(name: str) -> str:
    """Превращает короткое имя из API в реальное имя systemd-юнита."""
    settings = get_settings()
    if name == "api":
        return "crypto-api"
    return settings.bot_service_name  # default = "bot"


class LogsService:
    async def list_logs(
        self,
        *,
        unit: str = "bot",
        since: str | None = None,
        until: str | None = None,
        priority: str | None = None,  # "info" / "warning" / "error"
        q: str | None = None,
        limit: int = 200,
    ) -> LogsPageResponse:
        if unit not in _ALLOWED_UNITS:
            unit = "bot"
        controller = SystemdControl(_resolve_unit(unit))

        raw = await controller.journal_lines(
            since=since,
            until=until,
            priority=self._normalize_priority(priority),
            grep=q,
            limit=limit,
            as_json=True,
        )

        items: list[LogEntryDto] = []
        for line in raw.splitlines():
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue

            ts = self._parse_realtime(rec.get("__REALTIME_TIMESTAMP"))
            level = _PRIORITY_TO_LEVEL.get(str(rec.get("PRIORITY", "6")), "INFO")
            message = rec.get("MESSAGE") or ""
            if isinstance(message, list):
                # journal иногда отдаёт MESSAGE как массив байтов
                try:
                    message = bytes(message).decode("utf-8", errors="replace")
                except Exception:
                    message = str(message)

            items.append(
                LogEntryDto(
                    timestamp=ts,
                    level=level,
                    message=str(message),
                    unit=unit,
                )
            )

        # Сортировка по времени, чтобы отдать в хронологическом порядке.
        items.sort(key=lambda x: x.timestamp)
        return LogsPageResponse(items=items, has_more=len(items) >= limit)

    async def download(
        self,
        *,
        unit: str = "bot",
        since: str | None = None,
        until: str | None = None,
        priority: str | None = None,
    ) -> bytes:
        if unit not in _ALLOWED_UNITS:
            unit = "bot"
        controller = SystemdControl(_resolve_unit(unit))
        raw = await controller.journal_lines(
            since=since,
            until=until,
            priority=self._normalize_priority(priority),
            grep=None,
            limit=10_000,
            as_json=False,
        )
        return raw.encode("utf-8")

    @staticmethod
    def _normalize_priority(value: str | None) -> str | None:
        if not value:
            return None
        v = value.strip().lower()
        # journalctl принимает diapazon "warning..0" и т.п.
        return {
            "debug": "debug",
            "info": "info",
            "notice": "notice",
            "warning": "warning",
            "warn": "warning",
            "error": "err",
            "err": "err",
            "critical": "crit",
            "crit": "crit",
        }.get(v)

    @staticmethod
    def _parse_realtime(value: str | int | None) -> datetime:
        """journald пишет timestamp в микросекундах с эпохи."""
        if not value:
            return datetime.now(tz=timezone.utc)
        try:
            usec = int(value)
            return datetime.fromtimestamp(usec / 1_000_000, tz=timezone.utc)
        except (TypeError, ValueError):
            return datetime.now(tz=timezone.utc)
