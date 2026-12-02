"""Shared API response envelopes and pagination helpers."""

import math
from dataclasses import dataclass
from typing import Any, Generic, List, Tuple, TypeVar

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy.orm import Query as SqlAlchemyQuery

T = TypeVar("T")


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool


class APIResponse(BaseModel, Generic[T]):
    """Consistent single-resource response envelope."""

    success: bool = True
    data: T
    message: str | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Consistent list response envelope with pagination metadata."""

    success: bool = True
    data: List[T]
    meta: PaginationMeta
    message: str | None = None


@dataclass
class PaginationParams:
    page: int
    page_size: int
    sort_by: str | None = None
    sort_order: str = "asc"


def pagination_params(
    page: int = Query(1, ge=1, le=100_000),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str | None = Query(None, max_length=50),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
) -> PaginationParams:
    """Reusable FastAPI dependency for page/filter sorting controls."""
    return PaginationParams(page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order)


def paginate(query: SqlAlchemyQuery, params: PaginationParams) -> Tuple[List[Any], PaginationMeta]:
    """Apply offset/limit to a SQLAlchemy query and build response metadata."""
    total = query.count()
    items = query.offset((params.page - 1) * params.page_size).limit(params.page_size).all()
    total_pages = math.ceil(total / params.page_size) if total else 1
    meta = PaginationMeta(
        page=params.page,
        page_size=params.page_size,
        total=total,
        total_pages=total_pages,
        has_next=params.page < total_pages,
        has_prev=params.page > 1,
    )
    return items, meta
