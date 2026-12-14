"""
Reusable Backend Pagination, Filtering & Allowlist-Validated Sorting Utilities.
Prevents SQL injection / unvalidated ORDER BY clauses and guarantees consistent
PaginationMeta envelopes across all list endpoints.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from fastapi import Query
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.common.schemas import BaseSchema
from app.core.exceptions import ValidationException

ALLOWED_PAGE_SIZES: tuple[int, ...] = (10, 20, 50, 100)


class PaginationMeta(BaseSchema):
    """Standardized pagination, sorting & active filter metadata returned inside `meta`."""

    page: int = 1
    page_size: int = 20
    total_items: int = 0
    total_pages: int = 0
    has_next: bool = False
    has_previous: bool = False
    sort_by: str | None = None
    sort_order: Literal["asc", "desc"] = "desc"
    allowed_page_sizes: list[int] = list(ALLOWED_PAGE_SIZES)
    filters_applied: dict[str, Any] = {}


@dataclass(slots=True)
class ListQueryParams:
    """Reusable list query parameters parsed cleanly from FastAPI Query strings."""

    page: int = 1
    page_size: int = 20
    search: str | None = None
    sort_by: str | None = None
    sort_order: Literal["asc", "desc"] = "desc"
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def offset(self) -> int:
        """0-indexed SQL OFFSET derived from 1-indexed page and page_size."""
        return (self.page - 1) * self.page_size


def get_list_query_params(
    page: int = Query(1, ge=1, description="1-indexed page number"),
    page_size: int = Query(
        20,
        ge=1,
        le=100,
        description="Items per page (standard options: 10, 20, 50, 100)",
    ),
    search: str | None = Query(None, max_length=200, description="Case-insensitive text search"),
    sort_by: str | None = Query(
        None,
        max_length=160,
        description="Allowlist-validated column key (supports multi-column 'col:asc,col2:desc')",
    ),
    sort_order: Literal["asc", "desc"] = Query("desc", description="Primary sort direction"),
) -> ListQueryParams:
    """FastAPI dependency yielding validated ListQueryParams."""
    clean_search = search.strip() if search and search.strip() else None
    clean_sort = sort_by.strip() if sort_by and sort_by.strip() else None
    return ListQueryParams(
        page=page,
        page_size=page_size,
        search=clean_search,
        sort_by=clean_sort,
        sort_order=sort_order,
    )


def resolve_sort_expressions(
    *,
    sort_by: str | None,
    sort_order: str,
    allowed_columns: dict[str, Any],
    default_sort: tuple[str, Literal["asc", "desc"]] = ("created_at", "desc"),
) -> tuple[list[Any], str, Literal["asc", "desc"]]:
    """
    Resolves single or comma-separated multi-column sort specs strictly against an explicit
    allowlist mapping (`column_key -> SQLAlchemy column/expression`).
    Raises ValidationException (HTTP 422) on unsupported column names or directions.
    """
    normalized_dir: Literal["asc", "desc"] = "asc" if sort_order.lower() == "asc" else "desc"
    if not sort_by:
        def_key, def_dir = default_sort
        col = allowed_columns[def_key]
        expr = asc(col) if def_dir == "asc" else desc(col)
        return [expr], def_key, def_dir

    expressions: list[Any] = []
    primary_key: str | None = None
    primary_dir: Literal["asc", "desc"] = normalized_dir

    for raw_part in sort_by.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if ":" in part:
            col_key, dir_part = part.split(":", 1)
            col_key = col_key.strip()
            dir_val = dir_part.strip().lower()
            if dir_val not in ("asc", "desc"):
                raise ValidationException(
                    f"Invalid sort direction '{dir_val}'. Use 'asc' or 'desc'.",
                    details={"sort_by": sort_by},
                )
            col_dir: Literal["asc", "desc"] = "asc" if dir_val == "asc" else "desc"
        else:
            col_key = part
            col_dir = normalized_dir

        if col_key not in allowed_columns:
            raise ValidationException(
                f"Unsupported sort field '{col_key}'. Allowed: {', '.join(sorted(allowed_columns))}.",
                details={"sort_by": col_key, "allowed_fields": sorted(allowed_columns)},
            )
        col = allowed_columns[col_key]
        expressions.append(asc(col) if col_dir == "asc" else desc(col))
        if primary_key is None:
            primary_key = col_key
            primary_dir = col_dir

    if not expressions:
        def_key, def_dir = default_sort
        col = allowed_columns[def_key]
        return [asc(col) if def_dir == "asc" else desc(col)], def_key, def_dir

    assert primary_key is not None
    return expressions, primary_key, primary_dir


def build_pagination_meta(
    *,
    page: int,
    page_size: int,
    total_items: int,
    sort_by: str | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    filters_applied: dict[str, Any] | None = None,
) -> PaginationMeta:
    """Computes consistent pagination metadata for any collection size."""
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1 and total_pages > 0,
        sort_by=sort_by,
        sort_order=sort_order,
        allowed_page_sizes=list(ALLOWED_PAGE_SIZES),
        filters_applied={k: v for k, v in (filters_applied or {}).items() if v is not None},
    )


async def paginate_select(
    db: AsyncSession,
    stmt: Select[Any],
    *,
    params: ListQueryParams,
    allowed_sort_columns: dict[str, Any],
    default_sort: tuple[str, Literal["asc", "desc"]] = ("created_at", "desc"),
    filters_applied: dict[str, Any] | None = None,
) -> tuple[list[Any], PaginationMeta]:
    """
    Executes total count + allowlist-sorted server-side paginated query safely.
    Works cleanly with SQLAlchemy 2.0 ORM `select(Model)` statements under RLS.
    """
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total_items = int((await db.execute(count_stmt)).scalar() or 0)

    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=params.sort_by,
        sort_order=params.sort_order,
        allowed_columns=allowed_sort_columns,
        default_sort=default_sort,
    )
    offset = (params.page - 1) * params.page_size
    paged_stmt = stmt.order_by(*order_exprs).limit(params.page_size).offset(offset)
    items = list((await db.execute(paged_stmt)).scalars().all())
    meta = build_pagination_meta(
        page=params.page,
        page_size=params.page_size,
        total_items=total_items,
        sort_by=primary_sort,
        sort_order=primary_dir,
        filters_applied=filters_applied,
    )
    return items, meta
