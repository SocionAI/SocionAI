"""Public read-only blog and explicit Super Admin authoring endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import PlatformAdminRole
from app.core.database import get_db_session
from app.core.exceptions import ForbiddenException
from app.core.tenancy import require_platform_admin
from app.modules.cms import blog_service
from app.modules.cms.blog_schemas import (
    SLUG_PATTERN,
    BlogDraftDTO,
    BlogDraftInput,
    BlogPostDetail,
    BlogPostSummary,
)
from app.modules.identity.models import User

router = APIRouter(tags=["CMS Blog"])

BlogSlug = Annotated[str, Path(min_length=1, max_length=80, pattern=SLUG_PATTERN)]
Database = Annotated[AsyncSession, Depends(get_db_session)]


async def require_blog_super_admin(user: Annotated[User, Depends(require_platform_admin)]) -> None:
    # The general permission guard treats missing roles as Super Admin for legacy accounts.
    if getattr(user, "platform_role", None) != PlatformAdminRole.SUPER_ADMIN.value:
        raise ForbiddenException("Only platform Super Admins can manage blog posts.")


SuperAdmin = Depends(require_blog_super_admin)


@router.get("/public/blog/posts", response_model=StandardResponseEnvelope[list[BlogPostSummary]])
async def list_public_blog_posts(
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> StandardResponseEnvelope[list[BlogPostSummary]]:
    return StandardResponseEnvelope(
        data=await blog_service.list_public_posts(db, limit=limit, offset=offset)
    )


@router.get("/public/blog/posts/{slug}", response_model=StandardResponseEnvelope[BlogPostDetail])
async def get_public_blog_post(
    slug: BlogSlug, db: Database
) -> StandardResponseEnvelope[BlogPostDetail]:
    return StandardResponseEnvelope(data=await blog_service.get_public_post(db, slug=slug))


@router.get(
    "/platform/blog/posts/{slug}",
    response_model=StandardResponseEnvelope[BlogDraftDTO],
    dependencies=[SuperAdmin],
)
async def get_blog_draft(slug: BlogSlug, db: Database) -> StandardResponseEnvelope[BlogDraftDTO]:
    return StandardResponseEnvelope(data=await blog_service.get_draft(db, slug=slug))


@router.put(
    "/platform/blog/posts/{slug}",
    response_model=StandardResponseEnvelope[BlogDraftDTO],
    dependencies=[SuperAdmin],
)
async def save_blog_draft(
    slug: BlogSlug, payload: BlogDraftInput, db: Database
) -> StandardResponseEnvelope[BlogDraftDTO]:
    return StandardResponseEnvelope(
        data=await blog_service.save_draft(db, slug=slug, payload=payload)
    )


@router.post(
    "/platform/blog/posts/{slug}/publish",
    response_model=StandardResponseEnvelope[BlogPostDetail],
    dependencies=[SuperAdmin],
)
async def publish_blog_post(
    slug: BlogSlug, db: Database, version: Annotated[int, Query(ge=1)]
) -> StandardResponseEnvelope[BlogPostDetail]:
    return StandardResponseEnvelope(
        data=await blog_service.publish_post(db, slug=slug, version=version)
    )
