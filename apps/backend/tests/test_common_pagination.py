"""Unit tests for shared backend pagination, sorting allowlists, and SQL injection guards."""

from __future__ import annotations

import pytest
from sqlalchemy import Column, DateTime, Integer, String, table

from app.common.pagination import (
    ALLOWED_PAGE_SIZES,
    ListQueryParams,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.exceptions import ValidationException

_MOCK_TABLE = table(
    "mock_items",
    Column("id", Integer),
    Column("name", String),
    Column("status", String),
    Column("created_at", DateTime),
)

ALLOWED_COLS = {
    "name": _MOCK_TABLE.c.name,
    "status": _MOCK_TABLE.c.status,
    "created_at": _MOCK_TABLE.c.created_at,
}


def test_build_pagination_meta_computes_totals_and_navigation() -> None:
    meta = build_pagination_meta(
        page=2,
        page_size=20,
        total_items=45,
        sort_by="created_at",
        sort_order="desc",
        filters_applied={"status": "ACTIVE", "empty": None},
    )
    assert meta.total_pages == 3
    assert meta.has_next is True
    assert meta.has_previous is True
    assert meta.allowed_page_sizes == list(ALLOWED_PAGE_SIZES)
    assert meta.filters_applied == {"status": "ACTIVE"}

    last_page = build_pagination_meta(page=3, page_size=20, total_items=45)
    assert last_page.has_next is False
    assert last_page.has_previous is True

    empty_meta = build_pagination_meta(page=1, page_size=10, total_items=0)
    assert empty_meta.total_pages == 0
    assert empty_meta.has_next is False
    assert empty_meta.has_previous is False


def test_resolve_sort_expressions_single_and_multi_column() -> None:
    exprs, key, direction = resolve_sort_expressions(
        sort_by="status:asc,name:desc",
        sort_order="desc",
        allowed_columns=ALLOWED_COLS,
    )
    assert len(exprs) == 2
    assert key == "status"
    assert direction == "asc"


def test_resolve_sort_expressions_rejects_unlisted_column_injection() -> None:
    with pytest.raises(ValidationException) as exc:
        resolve_sort_expressions(
            sort_by="id; DROP TABLE users--",
            sort_order="asc",
            allowed_columns=ALLOWED_COLS,
        )
    assert "Unsupported sort field" in str(exc.value.message)

    with pytest.raises(ValidationException):
        resolve_sort_expressions(
            sort_by="name:sideways",
            sort_order="asc",
            allowed_columns=ALLOWED_COLS,
        )


def test_list_query_params_defaults() -> None:
    params = ListQueryParams()
    assert params.page == 1
    assert params.page_size == 20
    assert params.sort_order == "desc"
