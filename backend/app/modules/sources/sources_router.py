"""
HTTP-эндпоинты домена sources.

GET    /api/v1/sources                — список источников + статус
GET    /api/v1/sources/{name}/pings   — история пингов (для sparkline)
POST   /api/v1/sources/{name}/probe   — принудительная проба
GET    /api/v1/sources/ai/usage       — статистика AI за период
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.sources.sources_schemas import (
    AiUsageResponse,
    SourceItemDto,
    SourcePingsResponse,
    SourceProbeResponse,
)
from app.modules.sources.sources_service import SourcesService
from app.shared.shared_enums import SourceName

router = APIRouter(
    prefix="/sources",
    tags=["sources"],
    dependencies=[Depends(get_current_user)],
)

_VALID_NAMES = {s.value for s in SourceName}


def _validate_name(name: str) -> str:
    """Защищаем от произвольных значений на пути URL."""
    if name not in _VALID_NAMES:
        from app.core.core_exceptions import NotFoundError
        raise NotFoundError(message=f"Источник «{name}» не зарегистрирован")
    return name


@router.get("", response_model=list[SourceItemDto], summary="Все источники")
async def list_sources(session: AsyncSession = Depends(get_db_session)) -> list[SourceItemDto]:
    return await SourcesService(session).list_sources()


@router.get("/ai/usage", response_model=AiUsageResponse, summary="AI usage за период")
async def get_ai_usage(
    days: int = Query(7, ge=1, le=90),
    session: AsyncSession = Depends(get_db_session),
) -> AiUsageResponse:
    return await SourcesService(session).get_ai_usage(days=days)


@router.get(
    "/{name}/pings",
    response_model=SourcePingsResponse,
    summary="История пингов источника",
)
async def list_pings(
    name: str,
    minutes: int = Query(60, ge=5, le=24 * 60, description="Окно истории в минутах"),
    limit: int = Query(200, ge=1, le=1000),
    session: AsyncSession = Depends(get_db_session),
) -> SourcePingsResponse:
    name = _validate_name(name)
    since = datetime.now(tz=timezone.utc) - timedelta(minutes=minutes)
    return await SourcesService(session).list_pings(name, since=since, limit=limit)


@router.post(
    "/{name}/probe",
    response_model=SourceProbeResponse,
    summary="Принудительная проба источника",
)
async def probe_source_endpoint(
    name: str,
    session: AsyncSession = Depends(get_db_session),
) -> SourceProbeResponse:
    name = _validate_name(name)
    return await SourcesService(session).probe(name)
