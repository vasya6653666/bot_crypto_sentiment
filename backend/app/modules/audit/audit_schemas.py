"""
Схемы домена audit.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from app.shared.shared_base_schema import SharedBaseSchema


class AuditEntryDto(SharedBaseSchema):
    id: UUID
    user_id: UUID | None = None
    user_username: str | None = None
    action: str
    entity_type: str | None = None
    entity_id: str | None = None
    payload_before: dict[str, Any] | None = None
    payload_after: dict[str, Any] | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime
