"""
Сборщик роутеров API v1. Каждый домен подключается одной строкой.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.modules.auth.auth_router import router as auth_router
from app.modules.audit.audit_router import router as audit_router
from app.modules.control.control_router import router as control_router
from app.modules.dashboard.dashboard_router import router as dashboard_router
from app.modules.health.health_router import router as health_router
from app.modules.logs.logs_router import router as logs_router
from app.modules.realtime.realtime_router import router as realtime_router
from app.modules.settings.settings_router import router as settings_router
from app.modules.signals.signals_router import router as signals_router
from app.modules.sources.sources_router import router as sources_router
from app.modules.subscribers.subscribers_router import router as subscribers_router
from app.modules.trades.trades_router import router as trades_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(trades_router)
api_v1_router.include_router(signals_router)
api_v1_router.include_router(sources_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(subscribers_router)
api_v1_router.include_router(control_router)
api_v1_router.include_router(logs_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(health_router)
# WebSocket-роутер: путь /api/v1/ws
api_v1_router.include_router(realtime_router)
