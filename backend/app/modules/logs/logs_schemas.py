"""
Схемы домена logs.
"""

from __future__ import annotations

from datetime import datetime

from app.shared.shared_base_schema import SharedBaseSchema


class LogEntryDto(SharedBaseSchema):
    timestamp: datetime
    level: str
    message: str
    unit: str
    raw: str | None = None


class LogsPageResponse(SharedBaseSchema):
    items: list[LogEntryDto]
    has_more: bool
