"""
Подключение к Postgres через SQLAlchemy 2 (async).

Один engine на процесс, AsyncSessionLocal — фабрика сессий.
Используется и API-сервером, и ботом (когда мигрируем JSON → БД).

Пул:
    pool_size — постоянных соединений
    max_overflow — сколько ещё можно открыть в пиковую нагрузку
    pool_recycle — переоткрывать соединение через N сек, чтобы не ловить
                   разрыв от файрволла или idle timeout Postgres
    pool_pre_ping — проверять соединение перед использованием (подстраховка)
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.settings_app import get_settings


def _build_engine() -> AsyncEngine:
    """Создаёт engine на основе текущих настроек."""
    settings = get_settings()
    return create_async_engine(
        settings.database_url,
        echo=settings.database_echo,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_recycle=settings.database_pool_recycle_sec,
        pool_pre_ping=True,
        future=True,
    )


# Один engine на процесс. Ленивая инициализация через _engine_holder,
# чтобы импорт модуля не пытался поднять соединение во время сборки тестов.
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            expire_on_commit=False,
            class_=AsyncSession,
            autoflush=False,
        )
    return _session_factory


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """
    Контекст-менеджер для работы с БД вне FastAPI (миграции, фоновые задачи).
    Делает commit при успехе и rollback при исключении.
    """
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """
    Зависимость FastAPI: даёт сессию на запрос.
    Транзакцию открывает/коммитит/откатывает явно вызвавший код,
    либо репозиторий через `session.begin()`.
    """
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def dispose_engine() -> None:
    """Закрывает engine. Вызывать в lifespan-shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None
