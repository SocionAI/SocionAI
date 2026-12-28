"""Exercise the CMS blog API and its persisted snapshots without running Alembic."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from typing import cast
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.common.models import Base
from app.core.database import get_db_session
from app.core.exceptions import register_exception_handlers
from app.core.tenancy import get_current_user
from app.modules.cms import blog_service
from app.modules.cms.blog_models import BlogPost, BlogPostVersion
from app.modules.cms.router import router
from app.modules.identity.models import User

PUBLIC = "/api/v1/public/blog/posts"
ADMIN = "/api/v1/platform/blog/posts"
FIRST = {"title": "First title", "summary": "First summary", "paragraphs": ["One", "Two"]}
EDITED = {"title": "Edited title", "summary": "Edited summary", "paragraphs": ["New content"]}


@pytest.fixture
def blog_client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine, tables=[BlogPost.__table__, BlogPostVersion.__table__])

    async def use_test_db() -> AsyncIterator[AsyncSession]:
        # Bridge to the standard-library SQLite driver; no network or migration runner.
        with Session(engine) as session, session.begin():
            db = AsyncMock(spec=AsyncSession)
            db.execute.side_effect = session.execute
            db.scalar.side_effect = session.scalar
            db.add.side_effect = session.add
            db.flush.side_effect = session.flush
            yield cast(AsyncSession, db)

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_db_session] = use_test_db
    with TestClient(app) as client:
        yield client
    engine.dispose()


def _login(client: TestClient, *, platform_admin: bool, role: str | None) -> None:
    async def current_user() -> User:
        return User(is_platform_admin=platform_admin, platform_role=role)

    client.app.dependency_overrides[get_current_user] = current_user


def test_draft_edits_stay_private_until_explicit_publish(blog_client: TestClient) -> None:
    client = blog_client
    _login(client, platform_admin=True, role="SUPER_ADMIN")
    assert client.post(f"{ADMIN}/missing/publish?version=1").status_code == 404
    assert client.put(f"{ADMIN}/hello", json=FIRST).status_code == 200
    assert client.get(f"{PUBLIC}/hello").status_code == 404
    assert client.get(PUBLIC).json()["data"] == []
    assert client.post(f"{ADMIN}/hello/publish?version=1").status_code == 200

    first = client.get(f"{PUBLIC}/hello").json()["data"]
    assert first == {**FIRST, "slug": "hello", "published_at": first["published_at"]}
    assert client.put(f"{ADMIN}/hello", json=EDITED).status_code == 200
    assert client.get(f"{ADMIN}/hello").json()["data"] == {**EDITED, "slug": "hello", "version": 2}
    assert client.get(f"{PUBLIC}/hello").json()["data"] == first
    assert client.get(PUBLIC).json()["data"] == [
        {key: value for key, value in first.items() if key != "paragraphs"}
    ]

    assert client.post(f"{ADMIN}/hello/publish?version=1").status_code == 409
    assert client.get(f"{PUBLIC}/hello").json()["data"] == first
    assert client.post(f"{ADMIN}/hello/publish?version=2").status_code == 200
    second = client.get(f"{PUBLIC}/hello").json()["data"]
    assert second == {**EDITED, "slug": "hello", "published_at": second["published_at"]}
    assert client.post(f"{ADMIN}/hello/publish?version=2").status_code == 200
    assert client.get(f"{PUBLIC}/hello").json()["data"] == second
    assert client.get(PUBLIC).json()["data"] == [
        {key: value for key, value in second.items() if key != "paragraphs"}
    ]


def test_public_pagination_uses_latest_first_and_slug_tiebreak(
    blog_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:
            return next(timestamps)

    timestamps = iter(datetime(2026, 1, day, tzinfo=UTC) for day in (1, 2, 2))
    monkeypatch.setattr(blog_service, "datetime", FrozenDateTime)
    _login(blog_client, platform_admin=True, role="SUPER_ADMIN")
    for slug in ("old", "b-new", "a-new"):
        assert blog_client.put(f"{ADMIN}/{slug}", json=FIRST).status_code == 200
        assert blog_client.post(f"{ADMIN}/{slug}/publish?version=1").status_code == 200
    assert [item["slug"] for item in blog_client.get(PUBLIC).json()["data"]] == [
        "a-new",
        "b-new",
        "old",
    ]
    page = blog_client.get(PUBLIC, params={"limit": 1, "offset": 1}).json()
    assert page["success"] is True
    assert [item["slug"] for item in page["data"]] == ["b-new"]
    assert blog_client.get(PUBLIC, params={"offset": 3}).json()["data"] == []


@pytest.mark.parametrize(
    ("platform_admin", "role"),
    [(False, "SUPER_ADMIN"), (True, None), (True, "SUPPORT_ADMIN"), (True, ""), (True, "unknown")],
)
def test_requires_known_super_admin_role(
    blog_client: TestClient, platform_admin: bool, role: str | None
) -> None:
    _login(blog_client, platform_admin=platform_admin, role=role)
    assert blog_client.put(f"{ADMIN}/hello", json=FIRST).status_code == 403
    assert blog_client.post(f"{ADMIN}/hello/publish?version=1").status_code == 403
    assert blog_client.get(f"{ADMIN}/hello").status_code == 403


def test_anonymous_access_and_input_validation(blog_client: TestClient) -> None:
    assert blog_client.get(PUBLIC).status_code == 200
    assert blog_client.put(f"{PUBLIC}/hello", json=FIRST).status_code == 405
    assert blog_client.post(PUBLIC, json=FIRST).status_code == 405
    assert blog_client.put(f"{ADMIN}/hello", json=FIRST).status_code == 401
    assert blog_client.post(f"{ADMIN}/hello/publish?version=1").status_code == 401
    assert blog_client.get(f"{ADMIN}/hello").status_code == 401
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": 10_001}):
        assert blog_client.get(PUBLIC, params=params).status_code == 422

    _login(blog_client, platform_admin=True, role="SUPER_ADMIN")
    assert blog_client.put(f"{ADMIN}/Invalid_Slug", json=FIRST).status_code == 422
    for payload in (
        {**FIRST, "title": " "},
        {**FIRST, "paragraphs": [" "]},
        {**FIRST, "paragraphs": [{"text": "structured data"}]},
        {**FIRST, "published_at": "2026-01-01"},
    ):
        assert blog_client.put(f"{ADMIN}/hello", json=payload).status_code == 422
    assert blog_client.get(f"{ADMIN}/hello").status_code == 404
