"""
Базовая Pydantic-схема для всех ответов API.

camelCase в JSON, snake_case в Python — стандарт для проекта.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


def _to_camel(name: str) -> str:
    """snake_case → camelCase. Бережно с частями, начинающимися с цифры:
    `volume_5m_usd` → `volume5mUsd` (а не `volume5MUsd`)."""
    parts = name.split("_")
    if not parts:
        return name
    head = parts[0]
    tail = []
    for p in parts[1:]:
        if not p:
            continue
        # капитализируем только первый ASCII-литерал; цифры не трогаем
        if p[0].isalpha():
            tail.append(p[0].upper() + p[1:])
        else:
            tail.append(p)
    return head + "".join(tail)


class SharedBaseSchema(BaseModel):
    """Все DTO API наследуют это. JSON → camelCase, Python → snake_case."""

    model_config = ConfigDict(
        alias_generator=_to_camel,
        populate_by_name=True,
        from_attributes=True,
        str_strip_whitespace=True,
    )
