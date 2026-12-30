"""Service layer for Dynamic CMS Pages, Sections & Version Rollback."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cms.models import CmsPage, CmsPageVersion
from app.modules.cms.schemas import CmsPageDTO, CmsPageUpsertDTO

DEFAULT_CMS_SLUGS: dict[str, tuple[str, str]] = {
    "landing": ("SocionAI — Enterprise Agentic AI for Social Marketing", "MARKETING"),
    "pricing": ("Plans & Transparent Pricing", "COMMERCIAL"),
    "features": ("Omnichannel & Agentic AI Capabilities", "MARKETING"),
    "faq": ("Frequently Asked Questions", "SUPPORT"),
    "contact": ("Contact & Enterprise Support", "SUPPORT"),
    "terms": ("Terms and Conditions", "LEGAL"),
    "privacy": ("Privacy Policy", "LEGAL"),
    "cookies": ("Cookie Policy", "LEGAL"),
    "onboarding": ("Welcome & Workspace Onboarding", "ONBOARDING"),
    "maintenance": ("Scheduled Maintenance Notice", "SYSTEM"),
    "announcements": ("Product Announcements & Releases", "SYSTEM"),
}


async def ensure_default_pages(db: AsyncSession) -> None:
    existing = set((await db.execute(select(CmsPage.slug))).scalars().all())
    now = datetime.now(timezone.utc)
    for slug, (title, ptype) in DEFAULT_CMS_SLUGS.items():
        if slug in existing:
            continue
        page = CmsPage(
            slug=slug,
            title=title,
            page_type=ptype,
            status="PUBLISHED",
            seo_title=title,
            published_version=1,
            published_at=now,
        )
        db.add(page)
        await db.flush()
        db.add(
            CmsPageVersion(
                page_id=page.id,
                version=1,
                status="PUBLISHED",
                sections=[
                    {
                        "id": f"{slug}-hero",
                        "kind": "hero",
                        "order": 0,
                        "enabled": True,
                        "heading": title,
                        "subheading": "Managed dynamically from Super Admin CMS.",
                    }
                ],
                change_note="Initial seeded page",
            )
        )
    await db.flush()


async def _to_dto(db: AsyncSession, page: CmsPage, *, prefer_draft: bool = False) -> CmsPageDTO:
    q = select(CmsPageVersion).where(CmsPageVersion.page_id == page.id)
    if not prefer_draft:
        q = q.where(CmsPageVersion.version == page.published_version)
    else:
        q = q.order_by(desc(CmsPageVersion.version)).limit(1)
    ver = (await db.execute(q)).scalar_one_or_none()
    return CmsPageDTO(
        id=page.id,
        slug=page.slug,
        title=page.title,
        page_type=page.page_type,
        status=page.status,
        seo_title=page.seo_title,
        seo_description=page.seo_description,
        og_image_url=page.og_image_url,
        published_version=page.published_version,
        published_at=page.published_at,
        sections=list(ver.sections) if ver else [],
        updated_at=page.updated_at,
    )


async def list_pages(db: AsyncSession) -> list[CmsPageDTO]:
    await ensure_default_pages(db)
    pages = (await db.execute(select(CmsPage).order_by(CmsPage.slug))).scalars().all()
    return [await _to_dto(db, p, prefer_draft=True) for p in pages]


async def get_public_page(db: AsyncSession, *, slug: str) -> CmsPageDTO:
    await ensure_default_pages(db)
    page = (await db.execute(select(CmsPage).where(CmsPage.slug == slug))).scalar_one_or_none()
    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Page '{slug}' not found."
        )
    return await _to_dto(db, page, prefer_draft=False)


async def upsert_page_draft(
    db: AsyncSession, *, slug: str, payload: CmsPageUpsertDTO, actor_id: uuid.UUID
) -> CmsPageDTO:
    await ensure_default_pages(db)
    page = (await db.execute(select(CmsPage).where(CmsPage.slug == slug))).scalar_one_or_none()
    if page is None:
        page = CmsPage(slug=slug, title=payload.title, page_type=payload.page_type, status="DRAFT")
        db.add(page)
        await db.flush()
        next_ver = 1
    else:
        latest = (
            await db.execute(
                select(CmsPageVersion)
                .where(CmsPageVersion.page_id == page.id)
                .order_by(desc(CmsPageVersion.version))
                .limit(1)
            )
        ).scalar_one_or_none()
        next_ver = (latest.version + 1) if latest else 1

    page.title = payload.title
    page.page_type = payload.page_type
    page.seo_title = payload.seo_title
    page.seo_description = payload.seo_description
    page.og_image_url = payload.og_image_url
    ordered = sorted((s.model_dump() for s in payload.sections), key=lambda x: x.get("order", 0))
    db.add(
        CmsPageVersion(
            page_id=page.id,
            version=next_ver,
            status="DRAFT",
            sections=ordered,
            change_note=payload.change_note,
            created_by=actor_id,
        )
    )
    await db.flush()
    return await _to_dto(db, page, prefer_draft=True)


async def publish_page(db: AsyncSession, *, slug: str) -> CmsPageDTO:
    page = (await db.execute(select(CmsPage).where(CmsPage.slug == slug))).scalar_one_or_none()
    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Page '{slug}' not found."
        )
    latest = (
        await db.execute(
            select(CmsPageVersion)
            .where(CmsPageVersion.page_id == page.id)
            .order_by(desc(CmsPageVersion.version))
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest is not None:
        latest.status = "PUBLISHED"
        page.published_version = latest.version
    page.status = "PUBLISHED"
    page.published_at = datetime.now(timezone.utc)
    await db.flush()
    return await _to_dto(db, page, prefer_draft=False)
