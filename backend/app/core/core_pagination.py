"""
Параметры пагинации и обёртка для списочных ответов API.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams:
    """Используется как Depends(). По умолчанию 50, максимум 200."""

    def __init__(
        self,
        page: int = Query(1, ge=1, description="Номер страницы (1-индекс)"),
        page_size: int = Query(50, ge=1, le=200, alias="pageSize"),
    ):
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = Field(ge=1)
    pageSize: int = Field(ge=1)

    @classmethod
    def of(cls, items: list[T], total: int, params: PageParams) -> "Page[T]":
        return cls(items=items, total=total, page=params.page, pageSize=params.page_size)
