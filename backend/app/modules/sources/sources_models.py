"""
ORM-модели домена sources: пинги источников и дневные агрегаты использования.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.shared_base_model import SharedBaseModel, UuidPrimaryKeyMixin
from app.shared.shared_enums import SourceName


class SourceHealthPing(SharedBaseModel):
    """
    Лог пингов источников. Без UUID-PK — здесь миллионы записей,
    BIGSERIAL компактнее. Партиционирование по неделям планируется отдельной DDL.
    """
    __tablename__ = "sources_health_pings"
    __table_args__ = (
        Index("ix_sources_health_source_created", "source_name", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_name: Mapped[SourceName] = mapped_column(String(32), nullable=False)
    is_ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SourceUsageStat(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "sources_usage_stats"
    __table_args__ = (UniqueConstraint("source_name", "day", name="uq_source_day"),)

    source_name: Mapped[str] = mapped_column(String(32), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    requests_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    requests_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_consumed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
