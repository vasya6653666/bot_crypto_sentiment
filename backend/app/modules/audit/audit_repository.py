"""
Доступ к таблице audit_log_entries.
"""

from __future__ import annotations

import uuid
from typing import Any, Sequence

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.modules.audit.audit_models import AuditLogEntry
from app.modules.auth.auth_models import User


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        entity_type: str | None = None,
        entity_id: str | None = None,
        payload_before: dict[str, Any] | None = None,
        payload_after: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            user_id=user_id,
            action=action[:128],
            entity_type=(entity_type or None) and entity_type[:64],
            entity_id=(entity_id or None) and entity_id[:64],
            payload_before=payload_before,
            payload_after=payload_after,
            ip_address=ip_address,
            user_agent=(user_agent or None) and user_agent[:512],
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def list_paginated(
        self,
        *,
        action: str | None,
        entity_type: str | None,
        user_id: uuid.UUID | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[tuple[AuditLogEntry, str | None]], int]:
        # join к auth_users для отображения username в UI
        base = (
            select(AuditLogEntry, User.username)
            .outerjoin(User, AuditLogEntry.user_id == User.id)
            .order_by(desc(AuditLogEntry.created_at))
        )

        count_base = select(func.count()).select_from(AuditLogEntry)

        if action:
            base = base.where(AuditLogEntry.action == action)
            count_base = count_base.where(AuditLogEntry.action == action)
        if entity_type:
            base = base.where(AuditLogEntry.entity_type == entity_type)
            count_base = count_base.where(AuditLogEntry.entity_type == entity_type)
        if user_id:
            base = base.where(AuditLogEntry.user_id == user_id)
            count_base = count_base.where(AuditLogEntry.user_id == user_id)

        total = (await self.session.execute(count_base)).scalar_one()
        rows = (await self.session.execute(base.offset(offset).limit(limit))).all()
        return [(r[0], r[1]) for r in rows], int(total)
