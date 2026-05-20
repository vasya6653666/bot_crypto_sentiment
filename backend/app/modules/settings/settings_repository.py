"""
Доступ к таблицам settings_*.

В первой версии используется только для версионирования (config_versions)
и истории промпта (ai_prompt_versions). Сами значения настроек живут в
config.yaml — см. settings_yaml_sync.
"""

from __future__ import annotations

import uuid
from typing import Any, Sequence

from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.settings.settings_models import AiPromptVersion, ConfigVersion


class SettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ───────────── Версии конфига ─────────────

    async def add_config_version(
        self,
        *,
        snapshot: dict[str, Any],
        comment: str | None,
        applied_by_user_id: uuid.UUID | None,
    ) -> ConfigVersion:
        v = ConfigVersion(
            snapshot=snapshot,
            comment=comment,
            applied_by_user_id=applied_by_user_id,
        )
        self.session.add(v)
        await self.session.flush()
        return v

    async def list_config_versions(self, limit: int = 50) -> Sequence[ConfigVersion]:
        stmt = (
            select(ConfigVersion)
            .order_by(desc(ConfigVersion.version_number))
            .limit(limit)
        )
        return (await self.session.scalars(stmt)).all()

    # ───────────── Версии промпта ─────────────

    async def get_active_prompt(self) -> AiPromptVersion | None:
        stmt = select(AiPromptVersion).where(AiPromptVersion.is_active.is_(True)).limit(1)
        return await self.session.scalar(stmt)

    async def list_prompts(self, limit: int = 50) -> Sequence[AiPromptVersion]:
        stmt = (
            select(AiPromptVersion)
            .order_by(desc(AiPromptVersion.version_number))
            .limit(limit)
        )
        return (await self.session.scalars(stmt)).all()

    async def add_prompt_version(
        self,
        *,
        system_prompt: str,
        user_prompt_template: str,
        model_name: str,
        created_by_user_id: uuid.UUID | None,
    ) -> AiPromptVersion:
        latest = await self.session.scalar(
            select(AiPromptVersion).order_by(desc(AiPromptVersion.version_number)).limit(1)
        )
        next_number = (latest.version_number + 1) if latest else 1

        # Деактивируем предыдущие
        await self.session.execute(
            update(AiPromptVersion)
            .where(AiPromptVersion.is_active.is_(True))
            .values(is_active=False)
        )

        v = AiPromptVersion(
            version_number=next_number,
            system_prompt=system_prompt,
            user_prompt_template=user_prompt_template,
            model_name=model_name,
            is_active=True,
            created_by_user_id=created_by_user_id,
        )
        self.session.add(v)
        await self.session.flush()
        return v

    async def activate_prompt(self, version_id: uuid.UUID) -> AiPromptVersion | None:
        target = await self.session.get(AiPromptVersion, version_id)
        if not target:
            return None
        await self.session.execute(
            update(AiPromptVersion)
            .where(AiPromptVersion.is_active.is_(True))
            .values(is_active=False)
        )
        target.is_active = True
        await self.session.flush()
        return target
