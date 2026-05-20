"""
HTTP-эндпоинты управления сервисом.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.modules.audit.audit_service import audit_action
from app.modules.auth.auth_dependencies import get_current_user
from app.modules.auth.auth_models import User
from app.modules.control.control_schemas import (
    GitStatusDto,
    HealthCheckResponse,
    ServiceActionLogDto,
    ServiceActionResponse,
    ServiceStatusDto,
)
from app.modules.control.control_service import ControlService

router = APIRouter(
    prefix="/control",
    tags=["control"],
    dependencies=[Depends(get_current_user)],
)


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    return (
        getattr(request.state, "ip_address", None),
        getattr(request.state, "user_agent", None),
    )


@router.get("/status", response_model=ServiceStatusDto)
async def get_status(session: AsyncSession = Depends(get_db_session)) -> ServiceStatusDto:
    return await ControlService(session).get_status()


@router.get("/health", response_model=HealthCheckResponse)
async def get_health(session: AsyncSession = Depends(get_db_session)) -> HealthCheckResponse:
    return await ControlService(session).get_health()


@router.get("/git-status", response_model=GitStatusDto)
async def get_git_status(session: AsyncSession = Depends(get_db_session)) -> GitStatusDto:
    return await ControlService(session).get_git_status()


@router.get("/actions", response_model=list[ServiceActionLogDto])
async def list_actions(session: AsyncSession = Depends(get_db_session)) -> list[ServiceActionLogDto]:
    return await ControlService(session).list_actions()


@router.post("/start", response_model=ServiceActionResponse)
async def start(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ServiceActionResponse:
    result = await ControlService(session).start(user_id=user.id)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action="control.start",
        entity_type="service", entity_id="crypto-bot",
        payload_after={"result": result.result.value}, ip_address=ip, user_agent=ua,
    )
    return result


@router.post("/stop", response_model=ServiceActionResponse)
async def stop(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ServiceActionResponse:
    result = await ControlService(session).stop(user_id=user.id)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action="control.stop",
        entity_type="service", entity_id="crypto-bot",
        payload_after={"result": result.result.value}, ip_address=ip, user_agent=ua,
    )
    return result


@router.post("/restart", response_model=ServiceActionResponse)
async def restart(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ServiceActionResponse:
    result = await ControlService(session).restart(user_id=user.id)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action="control.restart",
        entity_type="service", entity_id="crypto-bot",
        payload_after={"result": result.result.value}, ip_address=ip, user_agent=ua,
    )
    return result


@router.post("/git-pull", response_model=ServiceActionResponse)
async def git_pull(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ServiceActionResponse:
    result = await ControlService(session).git_pull(user_id=user.id)
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action="control.git_pull",
        entity_type="service", entity_id="crypto-bot",
        payload_after={"result": result.result.value}, ip_address=ip, user_agent=ua,
    )
    return result
