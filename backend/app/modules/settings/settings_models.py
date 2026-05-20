"""
ORM-модели домена settings.

Таблицы:
    settings_config_entries       — все настройки в виде key/value/type
    settings_config_versions      — снимок всех значений после каждого apply
    settings_ai_prompt_versions   — версии системного промпта Claude (для отката)
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.shared_base_model import (
    SharedBaseModel,
    TimestampMixin,
    UuidPrimaryKeyMixin,
)
from app.shared.shared_enums import ConfigCategory, ConfigValueType


class ConfigEntry(UuidPrimaryKeyMixin, TimestampMixin, SharedBaseModel):
    __tablename__ = "settings_config_entries"

    key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    category: Mapped[ConfigCategory] = mapped_column(String(32), nullable=False, index=True)
    value_type: Mapped[ConfigValueType] = mapped_column(String(16), nullable=False)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_restart: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id", ondelete="SET NULL"),
        nullable=True,
    )


class ConfigVersion(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "settings_config_versions"

    version_number: Mapped[int] = mapped_column(
        Integer,
        Identity(always=False, start=1),
        unique=True,
        nullable=False,
    )
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AiPromptVersion(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "settings_ai_prompt_versions"
    __table_args__ = (UniqueConstraint("version_number", name="uq_prompt_version"),)

    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    user_prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
