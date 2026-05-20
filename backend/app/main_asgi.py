"""
Точка входа FastAPI. Связывает lifespan, middleware, маршрутизацию.

Запуск:
    uvicorn app.main_asgi:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.api_v1_router import api_v1_router
from app.core.core_database import dispose_engine, get_engine
from app.core.core_exceptions import register_exception_handlers
from app.core.core_logging import configure_logging, get_logger
from app.core.core_middlewares import RequestContextMiddleware
from app.core.core_redis import dispose_redis, get_redis
from app.settings_app import get_settings


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """
    Старт/остановка ресурсов: логи, проверка БД и Redis.
    Если что-то критичное недоступно — лог пишем, но процесс не падаем
    (это даст возможность health-эндпоинту корректно отдать not-ready).
    """
    configure_logging()
    log = get_logger("lifespan")
    settings = get_settings()
    log.info("starting", env=settings.app_env)

    # БД — пинг
    try:
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.exec_driver_sql("SELECT 1")
        log.info("db_ready")
    except Exception as e:
        log.warning("db_not_ready", error=str(e))

    # Redis — пинг
    try:
        await get_redis().ping()
        log.info("redis_ready")
    except Exception as e:
        log.warning("redis_not_ready", error=str(e))

    yield

    log.info("shutting_down")
    await dispose_engine()
    await dispose_redis()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Crypto Bot API",
        version="0.1.0",
        debug=settings.app_debug,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.app_debug else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.app_debug else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["x-request-id"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)

    # Подключаем все доменные роутеры
    app.include_router(api_v1_router)

    return app


app = create_app()
