"""
HTTP-эндпоинты домена logs.

GET /api/v1/logs           — постраничное чтение journalctl
GET /api/v1/logs/download  — выгрузка как plain-текст
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.modules.auth.auth_dependencies import get_current_user
from app.modules.logs.logs_schemas import LogsPageResponse
from app.modules.logs.logs_service import LogsService

router = APIRouter(
    prefix="/logs",
    tags=["logs"],
    dependencies=[Depends(get_current_user)],
)

UnitT = Literal["bot", "api"]


@router.get("", response_model=LogsPageResponse, summary="Список журнала")
async def list_logs(
    unit: UnitT = Query("bot"),
    since: str | None = Query(None, description='Например "5 minutes ago" или ISO'),
    until: str | None = Query(None),
    priority: str | None = Query(None, description="info | warning | error"),
    q: str | None = Query(None),
    limit: int = Query(200, ge=1, le=2000),
) -> LogsPageResponse:
    service = LogsService()
    return await service.list_logs(
        unit=unit, since=since, until=until,
        priority=priority, q=q, limit=limit,
    )


@router.get("/download", summary="Скачать журнал текстом")
async def download_logs(
    unit: UnitT = Query("bot"),
    since: str | None = Query(None),
    until: str | None = Query(None),
    priority: str | None = Query(None),
) -> Response:
    service = LogsService()
    body = await service.download(unit=unit, since=since, until=until, priority=priority)
    filename = f"{unit}-logs.txt"
    return Response(
        content=body,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
