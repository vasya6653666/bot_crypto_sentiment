"""
ORM-модели домена control: лог действий по управлению сервисом.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.shared_base_model import SharedBaseModel, UuidPrimaryKeyMixin
from app.shared.shared_enums import ServiceAction, ServiceActionResult


class ServiceActionLog(UuidPrimaryKeyMixin, SharedBaseModel):
    __tablename__ = "control_service_actions"

    action: Mapped[ServiceAction] = mapped_column(String(32), nullable=False)
    initiated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    result: Mapped[ServiceActionResult] = mapped_column(String(16), nullable=False)
    output: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
