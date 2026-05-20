"""
HTTP-эндпоинты домена audit.

GET /api/v1/audit — список записей (для админа). Фильтры: action, entityType, userId.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.core.core_pagination import Page, PageParams
from app.modules.audit.audit_schemas import AuditEntryDto
from app.modules.audit.audit_service import AuditService
from app.modules.auth.auth_dependencies import get_current_admin

router = APIRouter(
    prefix="/audit",
    tags=["audit"],
    dependencies=[Depends(get_current_admin)],
)


@router.get("", response_model=Page[AuditEntryDto], summary="Журнал действий пользователей")
async def list_audit(
    page_params: PageParams = Depends(),
    action: str | None = Query(None),
    entity_type: str | None = Query(None, alias="entityType"),
    user_id: uuid.UUID | None = Query(None, alias="userId"),
    session: AsyncSession = Depends(get_db_session),
) -> Page[AuditEntryDto]:
    items, total = await AuditService(session).list_paginated(
        action=action,
        entity_type=entity_type,
        user_id=user_id,
        offset=page_params.offset,
        limit=page_params.limit,
    )
    return Page.of(items, total, page_params)
