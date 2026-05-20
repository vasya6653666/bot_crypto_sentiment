"""
Базовый ORM-класс. От него наследуются все модели всех доменов.
Даёт каждой таблице:
    id          — UUID PK
    created_at  — TIMESTAMPTZ DEFAULT now()
    updated_at  — TIMESTAMPTZ автоматически обновляется при UPDATE
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class SharedBaseModel(DeclarativeBase):
    """Декларативный base. Все доменные модели наследуют его."""


class TimestampMixin:
    """Метаданные времени создания и обновления."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UuidPrimaryKeyMixin:
    """UUID-PK по умолчанию. Импортируется наряду с TimestampMixin."""

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
