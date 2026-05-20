"""
Сервис домена audit.

Помимо list/listing предоставляет helper `audit_action` — короткий способ
из любого роутера записать действие пользователя без таскания репозитория.
Helper открывает свою короткую сессию, чтобы не зависеть от транзакции вызова.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_session_factory
from app.core.core_logging import get_logger
from app.modules.audit.audit_repository import AuditRepository
from app.modules.audit.audit_schemas import AuditEntryDto

log = get_logger("audit")


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AuditRepository(session)

    async def list_paginated(
        self,
        *,
        action: str | None,
        entity_type: str | None,
        user_id: uuid.UUID | None,
        offset: int,
        limit: int,
    ) -> tuple[list[AuditEntryDto], int]:
        rows, total = await self.repo.list_paginated(
            action=action,
            entity_type=entity_type,
            user_id=user_id,
            offset=offset,
            limit=limit,
        )
        return [
            AuditEntryDto(
                id=e.id,
                user_id=e.user_id,
                user_username=username,
                action=e.action,
                entity_type=e.entity_type,
                entity_id=e.entity_id,
                payload_before=e.payload_before,
                payload_after=e.payload_after,
                ip_address=str(e.ip_address) if e.ip_address else None,
                user_agent=e.user_agent,
                created_at=e.created_at,
            )
            for e, username in rows
        ], total


async def audit_action(
    *,
    user_id: uuid.UUID | None,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    payload_before: dict[str, Any] | None = None,
    payload_after: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """
    Универсальный helper. Открывает короткоживущую сессию, пишет запись и коммитит.
    Гасит исключения — аудит не должен валить основное действие.
    """
    try:
        async with get_session_factory()() as session:
            await AuditRepository(session).add(
                user_id=user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                payload_before=payload_before,
                payload_after=payload_after,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            await session.commit()
    except Exception as exc:  # pragma: no cover
        log.warning("audit_write_failed", error=str(exc), action=action)
