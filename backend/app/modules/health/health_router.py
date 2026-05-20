"""
HTTP-эндпоинты health.

Открытые (без авторизации) — нужны load-balancer'у и мониторингу.
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.modules.health.health_schemas import HealthLiveDto, HealthReadyDto
from app.modules.health.health_service import HealthService

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=HealthLiveDto)
async def get_live() -> HealthLiveDto:
    """Лёгкая проверка: процесс жив. Не трогает БД/Redis."""
    return HealthLiveDto()


@router.get("/ready")
async def get_ready() -> JSONResponse:
    """Развёрнутая проверка: 200 если всё ОК, 503 если хоть один fail."""
    payload = await HealthService().get_ready()
    code = 200 if payload.status == "ok" else 503
    return JSONResponse(status_code=code, content=payload.model_dump(by_alias=True))
