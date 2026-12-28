"""FastAPI Router for Dynamic CMS Pages & Public Content."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import require_platform_admin
from app.modules.cms import service
from app.modules.cms.blog_router import router as blog_router
from app.modules.cms.newsletter_router import router as newsletter_router
from app.modules.cms.schemas import CmsPageDTO, CmsPageUpsertDTO
from app.modules.identity.models import User

router = APIRouter(tags=["Dynamic CMS"])
router.include_router(blog_router)
router.include_router(newsletter_router)


@router.get(
    "/public/pages/{slug}",
    response_model=StandardResponseEnvelope[CmsPageDTO],
    summary="Fetch published dynamic CMS page content & SEO metadata",
)
async def get_public_cms_page(
    slug: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CmsPageDTO]:
    data = await service.get_public_page(db, slug=slug)
    return StandardResponseEnvelope(success=True, data=data)


@router.get(
    "/platform/cms/pages",
    response_model=StandardResponseEnvelope[list[CmsPageDTO]],
    summary="List all managed CMS pages for Super Admin",
)
async def list_cms_pages(
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CmsPageDTO]]:
    data = await service.list_pages(db)
    return StandardResponseEnvelope(success=True, data=data)


@router.put(
    "/platform/cms/pages/{slug}",
    response_model=StandardResponseEnvelope[CmsPageDTO],
    summary="Save a new draft version of a CMS page",
)
async def upsert_cms_page(
    slug: str,
    payload: CmsPageUpsertDTO,
    admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CmsPageDTO]:
    data = await service.upsert_page_draft(db, slug=slug, payload=payload, actor_id=admin.id)
    return StandardResponseEnvelope(success=True, data=data)


@router.post(
    "/platform/cms/pages/{slug}/publish",
    response_model=StandardResponseEnvelope[CmsPageDTO],
    summary="Publish latest CMS page draft live",
)
async def publish_cms_page(
    slug: str,
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CmsPageDTO]:
    data = await service.publish_page(db, slug=slug)
    return StandardResponseEnvelope(success=True, data=data)
