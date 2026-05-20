"""
Лёгкий generic-репозиторий: CRUD-операции, общие для всех доменов.

Каждый домен делает свой `<domain>_repository.py`, наследует `SharedBaseRepository`
и добавляет специфические запросы (фильтры, агрегации).
"""

from __future__ import annotations

import uuid
from typing import Any, Generic, TypeVar

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.shared_base_model import SharedBaseModel

ModelT = TypeVar("ModelT", bound=SharedBaseModel)


class SharedBaseRepository(Generic[ModelT]):
    """Базовые операции: get_by_id, list, add, delete."""

    model: type[ModelT]

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, entity_id: uuid.UUID) -> ModelT | None:
        return await self.session.get(self.model, entity_id)

    async def list_all(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        stmt = select(self.model).limit(limit).offset(offset)
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete_by_id(self, entity_id: uuid.UUID) -> int:
        stmt = delete(self.model).where(self.model.id == entity_id)  # type: ignore[attr-defined]
        result = await self.session.execute(stmt)
        return result.rowcount or 0

    async def update_fields(self, entity: ModelT, **fields: Any) -> ModelT:
        for k, v in fields.items():
            setattr(entity, k, v)
        await self.session.flush()
        return entity
