"""Read published snapshots and manage immutable blog content revisions."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql import Select

from app.core.exceptions import ConflictException, ResourceNotFoundException
from app.modules.cms.blog_models import BlogPost, BlogPostVersion
from app.modules.cms.blog_schemas import (
    BlogDraftDTO,
    BlogDraftInput,
    BlogPostDetail,
    BlogPostSummary,
)


def _versions_for(slug: str) -> Select[tuple[BlogPostVersion]]:
    return (
        select(BlogPostVersion)
        .where(BlogPostVersion.slug == slug)
        .order_by(BlogPostVersion.version.desc())
        .limit(1)
    )


async def _latest_draft(db: AsyncSession, slug: str) -> BlogPostVersion:
    version = await db.scalar(_versions_for(slug))
    if version is None:
        raise ResourceNotFoundException("Blog post", slug)
    return version


async def _lock_post(db: AsyncSession, slug: str) -> None:
    # Lock the stable parent before selecting or appending a revision. The shared
    # session dependency holds this lock until the request commits or rolls back.
    locked = await db.scalar(select(BlogPost.slug).where(BlogPost.slug == slug).with_for_update())
    if locked is None:
        raise ResourceNotFoundException("Blog post", slug)


async def list_public_posts(db: AsyncSession, *, limit: int, offset: int) -> list[BlogPostSummary]:
    revision = BlogPostVersion
    newer = aliased(BlogPostVersion)
    newer_publication = (
        select(newer.slug)
        .where(
            newer.slug == revision.slug,
            newer.version > revision.version,
            newer.published_at.is_not(None),
        )
        .exists()
    )
    # The feed never loads paragraphs, draft content, or superseded publications.
    rows = await db.execute(
        select(revision.slug, revision.title, revision.summary, revision.published_at)
        .where(revision.published_at.is_not(None), ~newer_publication)
        .order_by(revision.published_at.desc(), revision.slug.asc())
        .limit(limit)
        .offset(offset)
    )
    return [BlogPostSummary.model_validate(row) for row in rows]


async def get_public_post(db: AsyncSession, *, slug: str) -> BlogPostDetail:
    revision = await db.scalar(_versions_for(slug).where(BlogPostVersion.published_at.is_not(None)))
    if revision is None:
        raise ResourceNotFoundException("Blog post", slug)
    return BlogPostDetail.model_validate(revision)


async def get_draft(db: AsyncSession, *, slug: str) -> BlogDraftDTO:
    return BlogDraftDTO.model_validate(await _latest_draft(db, slug))


async def save_draft(db: AsyncSession, *, slug: str, payload: BlogDraftInput) -> BlogDraftDTO:
    # ON CONFLICT also handles concurrent first writes to the same slug.
    await db.execute(
        insert(BlogPost).values(slug=slug).on_conflict_do_nothing(index_elements=["slug"])
    )
    await _lock_post(db, slug)
    latest_version = await db.scalar(_versions_for(slug).with_only_columns(BlogPostVersion.version))
    draft = BlogPostVersion(slug=slug, version=(latest_version or 0) + 1, **payload.model_dump())
    db.add(draft)
    await db.flush()
    return BlogDraftDTO.model_validate(draft)


async def publish_post(db: AsyncSession, *, slug: str, version: int) -> BlogPostDetail:
    await _lock_post(db, slug)
    draft = await _latest_draft(db, slug)
    if draft.version != version:
        raise ConflictException("The draft changed. Reload it before publishing.")
    if draft.published_at is None:
        draft.published_at = datetime.now(UTC)
        await db.flush()
    return BlogPostDetail.model_validate(draft)
