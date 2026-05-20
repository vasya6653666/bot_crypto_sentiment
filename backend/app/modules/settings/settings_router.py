"""
HTTP-эндпоинты домена settings.

GET / PUT /api/v1/settings/strategy
GET / PUT /api/v1/settings/ai
GET       /api/v1/settings/ai/prompt
PUT       /api/v1/settings/ai/prompt
GET       /api/v1/settings/ai/prompt/versions
POST      /api/v1/settings/ai/prompt/rollback/{version_id}
GET / PUT /api/v1/settings/sources
GET / PUT /api/v1/settings/notifier
POST      /api/v1/settings/notifier/test
GET / PUT /api/v1/settings/solana
GET / PUT /api/v1/settings/system
POST      /api/v1/settings/apply
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.core_database import get_db_session
from app.modules.audit.audit_service import audit_action
from app.modules.auth.auth_dependencies import get_current_admin, get_current_user
from app.modules.auth.auth_models import User
from app.modules.settings.settings_schemas import (
    AiPromptDto,
    AiPromptUpdate,
    AiSettings,
    AiSettingsUpdate,
    NotifierSettings,
    NotifierTestRequest,
    NotifierTestResponse,
    NotifierUpdate,
    SettingsApplyRequest,
    SettingsApplyResponse,
    SolanaSettings,
    SolanaUpdate,
    SourcesSettings,
    SourcesUpdate,
    StrategySettings,
    SystemSettings,
    SystemUpdate,
)
from app.modules.settings.settings_service import SettingsService

router = APIRouter(
    prefix="/settings",
    tags=["settings"],
    dependencies=[Depends(get_current_user)],
)


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    return (
        getattr(request.state, "ip_address", None),
        getattr(request.state, "user_agent", None),
    )


async def _audit_settings(
    request: Request,
    user: User,
    *,
    action: str,
    entity_id: str,
    payload_after: dict | None = None,
) -> None:
    ip, ua = _request_meta(request)
    await audit_action(
        user_id=user.id, action=action,
        entity_type="settings", entity_id=entity_id,
        payload_after=payload_after, ip_address=ip, user_agent=ua,
    )


# ───────────── strategy ─────────────


@router.get("/strategy", response_model=StrategySettings)
def get_strategy(session: AsyncSession = Depends(get_db_session)) -> StrategySettings:
    return SettingsService(session).get_strategy()


@router.put("/strategy", response_model=StrategySettings)
async def put_strategy(
    payload: StrategySettings,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> StrategySettings:
    result = SettingsService(session).update_strategy(payload)
    await _audit_settings(request, admin, action="settings.strategy.update", entity_id="strategy")
    return result


# ───────────── ai ─────────────


@router.get("/ai", response_model=AiSettings)
def get_ai(session: AsyncSession = Depends(get_db_session)) -> AiSettings:
    return SettingsService(session).get_ai()


@router.put("/ai", response_model=AiSettings)
async def put_ai(
    payload: AiSettingsUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> AiSettings:
    result = SettingsService(session).update_ai(payload)
    await _audit_settings(
        request, admin,
        action="settings.ai.update", entity_id="ai",
        payload_after={"apiKeyChanged": payload.api_key is not None and bool(payload.api_key.strip())},
    )
    return result


# ───────────── prompt ─────────────


@router.get("/ai/prompt", response_model=AiPromptDto)
async def get_prompt(session: AsyncSession = Depends(get_db_session)) -> AiPromptDto:
    return await SettingsService(session).get_prompt()


@router.put("/ai/prompt", response_model=AiPromptDto)
async def put_prompt(
    payload: AiPromptUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_admin),
) -> AiPromptDto:
    result = await SettingsService(session).update_prompt(payload, user_id=user.id)
    await _audit_settings(
        request, user,
        action="settings.prompt.create_version",
        entity_id=str(result.version_id) if result.version_id else "prompt",
        payload_after={"versionNumber": result.version_number},
    )
    return result


@router.get("/ai/prompt/versions", response_model=list[AiPromptDto])
async def list_prompt_versions(
    session: AsyncSession = Depends(get_db_session),
) -> list[AiPromptDto]:
    return await SettingsService(session).list_prompts()


@router.post("/ai/prompt/rollback/{version_id}", response_model=AiPromptDto)
async def rollback_prompt(
    version_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> AiPromptDto:
    result = await SettingsService(session).rollback_prompt(version_id)
    await _audit_settings(
        request, admin,
        action="settings.prompt.rollback",
        entity_id=str(version_id),
        payload_after={"versionNumber": result.version_number},
    )
    return result


# ───────────── sources ─────────────


@router.get("/sources", response_model=SourcesSettings)
def get_sources(session: AsyncSession = Depends(get_db_session)) -> SourcesSettings:
    return SettingsService(session).get_sources()


@router.put("/sources", response_model=SourcesSettings)
async def put_sources(
    payload: SourcesUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> SourcesSettings:
    result = SettingsService(session).update_sources(payload)
    await _audit_settings(request, admin, action="settings.sources.update", entity_id="sources")
    return result


# ───────────── notifier ─────────────


@router.get("/notifier", response_model=NotifierSettings)
def get_notifier(session: AsyncSession = Depends(get_db_session)) -> NotifierSettings:
    return SettingsService(session).get_notifier()


@router.put("/notifier", response_model=NotifierSettings)
async def put_notifier(
    payload: NotifierUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> NotifierSettings:
    result = SettingsService(session).update_notifier(payload)
    await _audit_settings(
        request, admin, action="settings.notifier.update", entity_id="notifier",
        payload_after={"tokenChanged": bool(payload.bot_token)},
    )
    return result


@router.post("/notifier/test", response_model=NotifierTestResponse)
async def post_notifier_test(
    payload: NotifierTestRequest,
    session: AsyncSession = Depends(get_db_session),
    _admin: User = Depends(get_current_admin),
) -> NotifierTestResponse:
    return await SettingsService(session).test_notifier(payload)


# ───────────── solana ─────────────


@router.get("/solana", response_model=SolanaSettings)
def get_solana(session: AsyncSession = Depends(get_db_session)) -> SolanaSettings:
    return SettingsService(session).get_solana()


@router.put("/solana", response_model=SolanaSettings)
async def put_solana(
    payload: SolanaUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> SolanaSettings:
    result = SettingsService(session).update_solana(payload)
    await _audit_settings(
        request, admin, action="settings.solana.update", entity_id="solana",
        payload_after={"privateKeyChanged": bool(payload.private_key)},
    )
    return result


# ───────────── system ─────────────


@router.get("/system", response_model=SystemSettings)
def get_system(session: AsyncSession = Depends(get_db_session)) -> SystemSettings:
    return SettingsService(session).get_system()


@router.put("/system", response_model=SystemSettings)
async def put_system(
    payload: SystemUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    admin: User = Depends(get_current_admin),
) -> SystemSettings:
    result = SettingsService(session).update_system(payload)
    await _audit_settings(request, admin, action="settings.system.update", entity_id="system")
    return result


# ───────────── apply ─────────────


@router.post("/apply", response_model=SettingsApplyResponse)
async def apply_settings(
    payload: SettingsApplyRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_admin),
) -> SettingsApplyResponse:
    result = await SettingsService(session).apply(payload, user_id=user.id)
    await _audit_settings(
        request, user, action="settings.apply", entity_id="config",
        payload_after={"versionNumber": result.version_number, "comment": payload.comment},
    )
    return result
