"""
Growth, Local SEO, Competitor, Backlinks, SMO, AI Optimization & Dashboard Services (Prompt 36 Sections 5, 10–14, 17).
"""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    confirm_usage,
    release_reservation,
    reserve_quota,
)
from app.core.exceptions import ConflictException, ResourceNotFoundException, ValidationException
from app.core.ssrf import SSRFBlockedException, validate_external_url
from app.core.tenancy import TenantContext
from app.modules.ai_engine.brand_context import assemble_brand_context
from app.modules.ai_engine.gateway import execute_text_with_failover, seed_ai_catalog
from app.modules.ai_engine.models import AiUsageRecord
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.analytics.date_utils import resolve_date_window
from app.modules.business.models import BusinessLocation
from app.modules.business.services import authorize_business_access, get_business
from app.modules.integrations.gbp.models import (
    GoogleBusinessLocation,
    GoogleBusinessLocationMapping,
    GoogleBusinessReview,
)
from app.modules.integrations.google_analytics.models import (
    GoogleAnalyticsBusinessMapping,
    GoogleAnalyticsMetricRecord,
)
from app.modules.integrations.gsc.adapter import GoogleSearchConsoleAdapter
from app.modules.integrations.linkedin.models import LinkedInBusinessMapping, LinkedInOrganization
from app.modules.integrations.meta.models import (
    MetaBusinessMapping,
    MetaFacebookPage,
    MetaInstagramAccount,
)
from app.modules.integrations.pinterest.models import PinterestAccount, PinterestBusinessMapping
from app.modules.integrations.x.models import XAccount, XBusinessMapping
from app.modules.integrations.youtube.models import YouTubeBusinessMapping, YouTubeChannel
from app.modules.publishing.models import ContentSchedule
from app.modules.seo.analyzers import (
    analyze_readability,
    extract_landing_page_cro_signals,
    parse_html_signals,
)
from app.modules.seo.backlinks import decrypt_provider_secret, resolve_backlink_provider
from app.modules.seo.crawler import fetch_single_landing_page
from app.modules.seo.models import (
    SeoAuditJob,
    SeoBacklinkObservation,
    SeoBacklinkProviderConfig,
    SeoCompetitorAuditSnapshot,
    SeoCompetitorDomain,
    SeoIssue,
    SeoKeyword,
    SeoRecommendation,
    SeoSocialOptimizationReport,
    SeoWebsite,
)
from app.modules.seo.schemas import (
    LandingPageCroAnalyzeRequestDTO,
    SeoAiOptimizeRequestDTO,
    SeoCompetitorCreateDTO,
    SeoSocialOptimizationAnalyzeDTO,
)
from app.modules.seo.service_core import (
    _enforce_quota_or_count,
    _find_gsc_connection,
    _resolve_gsc_token,
    _stage_seo_event,
    _upsert_recommendation,
    get_or_create_seo_settings,
    get_seo_website,
)


def _norm_phone(p: str | None) -> str:
    return re.sub(r"\D+", "", p or "")


def _norm_str(s: str | None) -> str:
    return " ".join((s or "").strip().lower().split())


# ── Search Console & GA4 Views ────────────────────────────────────────────────


async def get_search_console_performance(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    website_id: uuid.UUID,
    dimension: str = "query",
    search_type: str = "web",
    days: int = 30,
) -> dict[str, Any]:
    website = await get_seo_website(db, ctx=ctx, website_id=website_id)
    conn = await _find_gsc_connection(
        db,
        organization_id=ctx.organization.id,
        connection_id=website.gsc_connection_id,
    )
    if conn is None:
        return {
            "available": False,
            "availability_status": "NOT_CONNECTED",
            "status_reason": "No Google Search Console connection linked to this website.",
            "rows": [],
            "sitemaps": [],
        }
    token = await _resolve_gsc_token(db, conn)
    site_url = website.gsc_site_url or f"sc-domain:{website.primary_domain}"
    end_dt = datetime.now(timezone.utc).date()
    start_dt = end_dt - timedelta(days=max(1, min(days, 180)))
    adapter = GoogleSearchConsoleAdapter()
    perf = await adapter.query_search_analytics(
        access_token=token,
        site_url=site_url,
        start_date=start_dt.isoformat(),
        end_date=end_dt.isoformat(),
        dimensions=[dimension],
        row_limit=50,
        search_type=search_type,
    )
    sitemaps = await adapter.list_sitemaps(access_token=token, site_url=site_url)
    return {
        "available": True,
        "availability_status": "AVAILABLE",
        "site_url": site_url,
        "dimension": dimension,
        "search_type": search_type,
        "data_source": perf.get("data_source"),
        "rows": perf.get("rows", []),
        "sitemaps": sitemaps,
    }


async def inspect_website_url_in_gsc(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    website_id: uuid.UUID,
    inspection_url: str,
) -> dict[str, Any]:
    website = await get_seo_website(db, ctx=ctx, website_id=website_id)
    validated = await validate_external_url(inspection_url, require_https=False, resolve_dns=True)
    conn = await _find_gsc_connection(
        db,
        organization_id=ctx.organization.id,
        connection_id=website.gsc_connection_id,
    )
    if conn is None:
        return {
            "available": False,
            "availability_status": "NOT_CONNECTED",
            "status_reason": "Connect Google Search Console to run read-only URL Inspection.",
        }
    token = await _resolve_gsc_token(db, conn)
    site_url = website.gsc_site_url or f"sc-domain:{website.primary_domain}"
    return await GoogleSearchConsoleAdapter().inspect_url(
        access_token=token, site_url=site_url, inspection_url=validated
    )


# ── Local SEO Multi-Location Consistency ──────────────────────────────────────


async def analyze_local_seo(
    db: AsyncSession, *, ctx: TenantContext, business_id: uuid.UUID
) -> dict[str, Any]:
    biz = await get_business(db, business_id, organization_id=ctx.organization.id)
    await authorize_business_access(db, ctx, business_id, Permission.SEO_VIEW.value)

    locations = list(
        (
            await db.execute(
                select(BusinessLocation)
                .where(
                    BusinessLocation.organization_id == ctx.organization.id,
                    BusinessLocation.business_id == business_id,
                    BusinessLocation.is_deleted.is_(False),
                )
                .order_by(BusinessLocation.is_primary.desc(), BusinessLocation.name)
            )
        )
        .scalars()
        .all()
    )

    gbp_mappings = list(
        (
            await db.execute(
                select(GoogleBusinessLocationMapping, GoogleBusinessLocation)
                .join(
                    GoogleBusinessLocation,
                    GoogleBusinessLocation.id == GoogleBusinessLocationMapping.gbp_location_id,
                )
                .where(
                    GoogleBusinessLocationMapping.organization_id == ctx.organization.id,
                    GoogleBusinessLocationMapping.business_id == business_id,
                )
            )
        ).all()
    )
    gbp_by_loc_id: dict[uuid.UUID, GoogleBusinessLocation] = {
        m.location_id: gloc for m, gloc in gbp_mappings if m.location_id is not None
    }
    fallback_gbp = gbp_mappings[0][1] if gbp_mappings else None

    scorecards: list[dict[str, Any]] = []
    inconsistencies_total = 0

    for loc in locations:
        gloc = gbp_by_loc_id.get(loc.id) or (fallback_gbp if loc.is_primary else None)
        issues: list[dict[str, Any]] = []
        completeness_checks = [
            bool(loc.name),
            bool(loc.address_line1 and loc.city and loc.country),
            bool(loc.phone or biz.phone),
            bool(loc.website or biz.website),
            bool(biz.category_id),
            bool(biz.short_description or biz.long_description),
        ]
        completeness_score = round(
            (sum(1 for c in completeness_checks if c) / len(completeness_checks)) * 100
        )

        if gloc is None:
            issues.append(
                {
                    "field": "gbp_connection",
                    "severity": "MEDIUM",
                    "message": "No Google Business Profile location mapped to this branch.",
                }
            )
        else:
            if _norm_str(loc.name) != _norm_str(gloc.title):
                issues.append(
                    {
                        "field": "name",
                        "severity": "HIGH",
                        "damco_value": loc.name,
                        "gbp_value": gloc.title,
                        "message": "Business branch name differs from Google Business Profile title.",
                    }
                )
            damco_phone = _norm_phone(loc.phone or biz.phone)
            gbp_phone = _norm_phone(gloc.primary_phone)
            if damco_phone and gbp_phone and damco_phone != gbp_phone:
                issues.append(
                    {
                        "field": "phone",
                        "severity": "HIGH",
                        "damco_value": loc.phone or biz.phone,
                        "gbp_value": gloc.primary_phone,
                        "message": "Phone number mismatch between DAMCO branch and GBP listing.",
                    }
                )
            damco_web = _norm_str(loc.website or biz.website).rstrip("/")
            gbp_web = _norm_str(gloc.website_uri).rstrip("/")
            if damco_web and gbp_web and damco_web != gbp_web:
                issues.append(
                    {
                        "field": "website",
                        "severity": "MEDIUM",
                        "damco_value": loc.website or biz.website,
                        "gbp_value": gloc.website_uri,
                        "message": "Website URL mismatch between DAMCO branch and GBP listing.",
                    }
                )
            gbp_addr = gloc.address_payload or {}
            gbp_city = _norm_str(str(gbp_addr.get("locality") or ""))
            if gbp_city and _norm_str(loc.city) != gbp_city:
                issues.append(
                    {
                        "field": "address",
                        "severity": "HIGH",
                        "damco_value": f"{loc.address_line1}, {loc.city}",
                        "gbp_value": str(gbp_addr),
                        "message": "City/address mismatch between DAMCO branch and GBP storefront address.",
                    }
                )
            if not (gloc.regular_hours_payload or {}).get("periods"):
                issues.append(
                    {
                        "field": "regular_hours",
                        "severity": "MEDIUM",
                        "message": "Google Business Profile regular hours are empty.",
                    }
                )
            if not gloc.profile_description:
                issues.append(
                    {
                        "field": "description",
                        "severity": "LOW",
                        "message": "Google Business Profile description is empty.",
                    }
                )

        inconsistencies_total += len(issues)
        if issues:
            fp = hashlib.sha256(f"LOCAL_SEO|{loc.id}|{len(issues)}".encode("utf-8")).hexdigest()
            await _upsert_recommendation(
                db,
                organization_id=ctx.organization.id,
                website_id=None,
                business_id=biz.id,
                source="LOCAL_SEO",
                affected_resource=f"location:{loc.id} ({loc.name})",
                title=f"Local SEO consistency check for {loc.name}",
                description="; ".join(i["message"] for i in issues[:4]),
                priority="HIGH" if any(i["severity"] == "HIGH" for i in issues) else "MEDIUM",
                evidence={"issues": issues},
                suggested_action="Review NAP, website, hours, and categories and approve explicit GBP sync.",
                dedup_fingerprint=fp,
            )
            _stage_seo_event(
                db,
                organization_id=ctx.organization.id,
                business_id=biz.id,
                event_type="seo.local_profile_inconsistency",
                facts={
                    "business_id": str(biz.id),
                    "location_id": str(loc.id),
                    "status": "INCONSISTENT",
                },
            )

        scorecards.append(
            {
                "location_id": str(loc.id),
                "location_name": loc.name,
                "city": loc.city,
                "country": loc.country,
                "is_primary": loc.is_primary,
                "completeness_score": completeness_score,
                "gbp_connected": gloc is not None,
                "gbp_verified": bool(gloc.is_verified) if gloc else False,
                "gbp_title": gloc.title if gloc else None,
                "inconsistencies": issues,
                "consistency_status": "CONSISTENT" if not issues else "NEEDS_REVIEW",
            }
        )

    recent_reviews = list(
        (
            await db.execute(
                select(GoogleBusinessReview)
                .where(GoogleBusinessReview.organization_id == ctx.organization.id)
                .order_by(desc(GoogleBusinessReview.review_created_at))
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    review_items = [
        {
            "review_id": str(r.id),
            "reviewer_name": r.reviewer_display_name,
            "star_rating": r.star_rating,
            "comment": r.comment,
            "reply_status": r.reply_status,
            "requires_human_approval": True,
            "suggested_reply_draft": (
                f"Thank you for sharing your feedback with {biz.name}. "
                + (
                    "We appreciate your positive rating!"
                    if (r.star_rating in ("FOUR", "FIVE"))
                    else "Please contact our support team so our local manager can assist you directly."
                )
            ),
        }
        for r in recent_reviews
    ]
    await db.flush()
    return {
        "business_id": str(biz.id),
        "business_name": biz.name,
        "locations_count": len(scorecards),
        "inconsistencies_total": inconsistencies_total,
        "location_scorecards": scorecards,
        "recent_reviews": review_items,
        "governance_note": "External Google Business Profile listings are never auto-modified without explicit operator approval.",
    }


# ── Competitor Analysis ───────────────────────────────────────────────────────


async def create_competitor(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoCompetitorCreateDTO
) -> SeoCompetitorDomain:
    await get_business(db, payload.business_id, organization_id=ctx.organization.id)
    await authorize_business_access(
        db, ctx, payload.business_id, Permission.SEO_COMPETITORS_MANAGE.value
    )
    count = int(
        (
            await db.execute(
                select(func.count(SeoCompetitorDomain.id)).where(
                    SeoCompetitorDomain.organization_id == ctx.organization.id,
                    SeoCompetitorDomain.is_deleted.is_(False),
                )
            )
        ).scalar_one()
        or 0
    )
    await _enforce_quota_or_count(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.competitors.max",
        current_count=count,
    )
    validated_url = await validate_external_url(
        payload.competitor_url, require_https=False, resolve_dns=True
    )
    domain = (urlparse(validated_url).hostname or "").lower().removeprefix("www.")
    dup = (
        await db.execute(
            select(SeoCompetitorDomain).where(
                SeoCompetitorDomain.organization_id == ctx.organization.id,
                SeoCompetitorDomain.business_id == payload.business_id,
                SeoCompetitorDomain.competitor_domain == domain,
                SeoCompetitorDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictException(f"Competitor '{domain}' is already tracked for this business.")

    comp = SeoCompetitorDomain(
        organization_id=ctx.organization.id,
        website_id=payload.website_id,
        business_id=payload.business_id,
        location_id=payload.location_id,
        competitor_name=payload.competitor_name.strip(),
        competitor_domain=domain,
        competitor_url=validated_url,
        notes=payload.notes,
    )
    db.add(comp)
    await db.flush()
    return comp


async def analyze_competitor_public_snapshot(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    competitor_id: uuid.UUID,
    transport: httpx.AsyncBaseTransport | None = None,
) -> SeoCompetitorAuditSnapshot:
    comp = (
        await db.execute(
            select(SeoCompetitorDomain).where(
                SeoCompetitorDomain.id == competitor_id,
                SeoCompetitorDomain.organization_id == ctx.organization.id,
                SeoCompetitorDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if comp is None:
        raise ResourceNotFoundException("Competitor domain not found.")
    await authorize_business_access(
        db, ctx, comp.business_id, Permission.SEO_COMPETITORS_MANAGE.value
    )
    await validate_external_url(comp.competitor_url, require_https=False, resolve_dns=True)

    eff_transport = transport
    if (
        eff_transport is None
        and get_settings().ENABLE_SANDBOX_MODE
        and comp.competitor_domain.endswith((".example.com", ".example.org", ".example.net"))
    ):
        eff_transport = httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                text=(
                    f'<html lang="en"><head><title>{comp.competitor_name} | Public Benchmark</title>'
                    f'<meta name="description" content="Publicly visible landing copy for {comp.competitor_name}." />'
                    f'<meta name="viewport" content="width=device-width, initial-scale=1" />'
                    f'<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization"}}</script>'
                    f"</head><body><h1>{comp.competitor_name}</h1><h2>Local Services</h2><h2>Pricing</h2></body></html>"
                ),
                headers={"content-type": "text/html"},
            )
        )

    kwargs: dict[str, Any] = {"timeout": 10.0, "follow_redirects": False}
    if eff_transport is not None:
        kwargs["transport"] = eff_transport

    t0 = time.monotonic()
    async with httpx.AsyncClient(**kwargs) as client:
        resp = await client.get(comp.competitor_url)
    elapsed_ms = int((time.monotonic() - t0) * 1000)
    sig = parse_html_signals(resp.text if resp.status_code < 400 else "")
    topics = [h for h in (sig.headings["h1"] + sig.headings["h2"]) if h][:12]
    score = (
        50
        + (15 if sig.title else 0)
        + (15 if sig.meta_description else 0)
        + (10 if sig.has_viewport_meta else 0)
        + (10 if sig.json_ld_blocks else 0)
    )

    snap = SeoCompetitorAuditSnapshot(
        organization_id=ctx.organization.id,
        competitor_id=comp.id,
        page_title=sig.title,
        meta_description=sig.meta_description,
        content_topics_json=topics,
        structured_data_types_json=[
            str(b.get("@type"))
            for b in sig.json_ld_blocks
            if isinstance(b, dict) and b.get("@type")
        ],
        response_time_ms=elapsed_ms,
        heuristic_score=score,
        indicators_json={
            "status_code": resp.status_code,
            "word_count": sig.word_count,
            "has_open_graph": bool(sig.open_graph),
        },
    )
    db.add(snap)
    comp.last_analyzed_at = datetime.now(timezone.utc)
    comp.latest_health_score = score
    comp.latest_snapshot_json = {
        "page_title": sig.title,
        "meta_description": sig.meta_description,
        "topics": topics,
        "response_time_ms": elapsed_ms,
        "data_source": "PUBLIC_HTTP_METADATA",
    }
    await db.flush()
    return snap


async def list_competitors(
    db: AsyncSession, *, ctx: TenantContext, business_id: uuid.UUID | None = None
) -> list[SeoCompetitorDomain]:
    stmt = select(SeoCompetitorDomain).where(
        SeoCompetitorDomain.organization_id == ctx.organization.id,
        SeoCompetitorDomain.is_deleted.is_(False),
    )
    if business_id is not None:
        await authorize_business_access(db, ctx, business_id, Permission.SEO_VIEW.value)
        stmt = stmt.where(SeoCompetitorDomain.business_id == business_id)
    return list(
        (await db.execute(stmt.order_by(desc(SeoCompetitorDomain.created_at)))).scalars().all()
    )


# ── Backlinks (Provider-Gated) ────────────────────────────────────────────────


async def get_or_sync_backlinks(
    db: AsyncSession, *, ctx: TenantContext, website_id: uuid.UUID, sync_now: bool = False
) -> dict[str, Any]:
    website = await get_seo_website(db, ctx=ctx, website_id=website_id)
    cfg_settings = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    provider_key = cfg_settings.backlink_provider_key or "none"

    prov_cfg = (
        await db.execute(
            select(SeoBacklinkProviderConfig).where(
                SeoBacklinkProviderConfig.organization_id == ctx.organization.id,
                SeoBacklinkProviderConfig.provider_key == provider_key,
                SeoBacklinkProviderConfig.is_enabled.is_(True),
            )
        )
    ).scalar_one_or_none()

    if prov_cfg is None or provider_key == "none":
        return {
            "available": False,
            "availability_status": "UNAVAILABLE",
            "provider_key": "none",
            "status_reason": (
                "No authorized backlink provider is connected. Configure a licensed backlink "
                "provider in SEO Settings / Admin Governance."
            ),
            "summary": {"total_backlinks": 0, "referring_domains": 0},
            "items": [],
        }

    if sync_now:
        await authorize_business_access(
            db, ctx, website.business_id, Permission.SEO_BACKLINKS_MANAGE.value
        )
        adapter = resolve_backlink_provider(prov_cfg.provider_key)
        secret = decrypt_provider_secret(
            prov_cfg.encrypted_api_key, organization_id=ctx.organization.id
        )
        res = await adapter.fetch_backlinks(domain_name=website.primary_domain, api_key=secret)
        if not res.available:
            return {
                "available": False,
                "availability_status": "UNAVAILABLE",
                "provider_key": res.provider_key,
                "status_reason": res.status_reason,
                "summary": {"total_backlinks": 0, "referring_domains": 0},
                "items": [],
            }
        # Replace latest snapshot observations cleanly for this website+provider
        old_rows = (
            (
                await db.execute(
                    select(SeoBacklinkObservation).where(
                        SeoBacklinkObservation.organization_id == ctx.organization.id,
                        SeoBacklinkObservation.website_id == website.id,
                        SeoBacklinkObservation.provider_key == res.provider_key,
                    )
                )
            )
            .scalars()
            .all()
        )
        for o in old_rows:
            await db.delete(o)
        for item in res.items:
            db.add(
                SeoBacklinkObservation(
                    organization_id=ctx.organization.id,
                    website_id=website.id,
                    provider_key=res.provider_key,
                    referring_domain=item.referring_domain,
                    source_url=item.source_url,
                    target_url=item.target_url,
                    anchor_text=item.anchor_text,
                    link_type=item.link_type,
                    link_status=item.link_status,
                    first_seen_at=item.first_seen_at,
                    last_seen_at=item.last_seen_at,
                )
            )
        await db.flush()

    rows = list(
        (
            await db.execute(
                select(SeoBacklinkObservation)
                .where(
                    SeoBacklinkObservation.organization_id == ctx.organization.id,
                    SeoBacklinkObservation.website_id == website.id,
                )
                .order_by(desc(SeoBacklinkObservation.last_seen_at))
            )
        )
        .scalars()
        .all()
    )
    ref_domains = len({r.referring_domain for r in rows})
    return {
        "available": True,
        "availability_status": "AVAILABLE" if rows else "NOT_SYNCHRONIZED",
        "provider_key": prov_cfg.provider_key,
        "status_reason": None
        if rows
        else "Provider configured; click Sync Backlinks to fetch records.",
        "summary": {"total_backlinks": len(rows), "referring_domains": ref_domains},
        "items": rows,
    }


# ── Social Media Optimization (SMO) ───────────────────────────────────────────


def _evaluate_caption_and_links(
    *, platform: str, caption: str | None, target_url: str | None
) -> tuple[list[str], list[str], dict[str, Any]]:
    hashtags: list[str] = []
    media_recs: list[str] = []
    if platform == "instagram":
        hashtags = ["#LocalBusiness", "#BrandGrowth", "#CustomerExperience", "#ExploreMore"]
        media_recs.append(
            "Use 4:5 portrait (1080x1350) or 9:16 Reels vertical video with alt text."
        )
    elif platform == "linkedin":
        hashtags = ["#B2B", "#GrowthStrategy", "#Enterprise", "#IndustryInsights"]
        media_recs.append(
            "Use 1200x627 landscape links, multi-page PDF carousels, or native 16:9 video."
        )
    elif platform == "x":
        hashtags = ["#Marketing", "#Growth"]
        media_recs.append(
            "Keep posts concise (<=280 chars for standard tier) with 1–2 relevant tags and 16:9 media."
        )
    elif platform == "youtube":
        hashtags = ["#HowTo", "#Tutorial", "#BrandStory"]
        media_recs.append(
            "Include 1280x720 custom thumbnail, keyword-rich first 150 chars, and chapters."
        )
    elif platform == "pinterest":
        hashtags = []
        media_recs.append(
            "Use 2:3 vertical Pin (1000x1500), descriptive title (<=100 chars), and alt text."
        )
    else:
        hashtags = ["#LocalCommunity", "#Updates"]
        media_recs.append("Use crisp 1200x630 visual assets and clear CTA buttons.")

    link_opt: dict[str, Any] = {"has_target_url": bool(target_url), "utm_ready": False}
    if target_url:
        parsed = urlparse(target_url)
        has_utm = "utm_source=" in (parsed.query or "").lower()
        link_opt["utm_ready"] = has_utm
        link_opt["recommended_url"] = (
            target_url
            if has_utm
            else f"{target_url}{'&' if parsed.query else '?'}utm_source={platform}&utm_medium=social_smo"
        )
    if caption:
        existing_tags = re.findall(r"#\w+", caption)
        link_opt["caption_length"] = len(caption)
        link_opt["caption_hashtags_count"] = len(existing_tags)
    return hashtags, media_recs, link_opt


async def run_smo_analysis(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoSocialOptimizationAnalyzeDTO
) -> list[SeoSocialOptimizationReport]:
    biz = await get_business(db, payload.business_id, organization_id=ctx.organization.id)
    await authorize_business_access(db, ctx, payload.business_id, Permission.SEO_SMO_MANAGE.value)
    if payload.target_url:
        await validate_external_url(payload.target_url, require_https=False, resolve_dns=True)

    since_30d = datetime.now(timezone.utc) - timedelta(days=30)
    schedules_count = int(
        (
            await db.execute(
                select(func.count(ContentSchedule.id)).where(
                    ContentSchedule.organization_id == ctx.organization.id,
                    ContentSchedule.business_id == biz.id,
                    ContentSchedule.created_at >= since_30d,
                )
            )
        ).scalar_one()
        or 0
    )
    consistency_score = min(100, 30 + schedules_count * 10)

    discovered_profiles: list[dict[str, Any]] = []
    if "facebook" in payload.platforms:
        fb_rows = (
            (
                await db.execute(
                    select(MetaFacebookPage)
                    .join(
                        MetaBusinessMapping,
                        MetaBusinessMapping.facebook_page_db_id == MetaFacebookPage.id,
                    )
                    .where(
                        MetaFacebookPage.organization_id == ctx.organization.id,
                        MetaBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for p in fb_rows:
            discovered_profiles.append(
                {
                    "platform": "facebook",
                    "ref": p.page_id,
                    "name": p.page_name,
                    "has_bio": bool(p.about),
                    "has_link": bool(p.website),
                    "has_image": bool(p.profile_image_url),
                }
            )
    if "instagram" in payload.platforms:
        ig_rows = (
            (
                await db.execute(
                    select(MetaInstagramAccount)
                    .join(
                        MetaBusinessMapping,
                        MetaBusinessMapping.instagram_account_db_id == MetaInstagramAccount.id,
                    )
                    .where(
                        MetaInstagramAccount.organization_id == ctx.organization.id,
                        MetaBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for ig in ig_rows:
            discovered_profiles.append(
                {
                    "platform": "instagram",
                    "ref": ig.ig_user_id,
                    "name": ig.username,
                    "has_bio": bool(ig.biography),
                    "has_link": True,
                    "has_image": bool(ig.profile_image_url),
                }
            )
    if "linkedin" in payload.platforms:
        li_rows = (
            (
                await db.execute(
                    select(LinkedInOrganization)
                    .join(
                        LinkedInBusinessMapping,
                        LinkedInBusinessMapping.linkedin_organization_db_id
                        == LinkedInOrganization.id,
                    )
                    .where(
                        LinkedInOrganization.organization_id == ctx.organization.id,
                        LinkedInBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for li in li_rows:
            discovered_profiles.append(
                {
                    "platform": "linkedin",
                    "ref": li.linkedin_org_id,
                    "name": li.localized_name,
                    "has_bio": bool(li.vanity_name),
                    "has_link": bool(li.website_url),
                    "has_image": bool(li.logo_url),
                }
            )
    if "x" in payload.platforms:
        x_rows = (
            (
                await db.execute(
                    select(XAccount)
                    .join(XBusinessMapping, XBusinessMapping.x_account_db_id == XAccount.id)
                    .where(
                        XAccount.organization_id == ctx.organization.id,
                        XBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for x in x_rows:
            discovered_profiles.append(
                {
                    "platform": "x",
                    "ref": x.x_user_id,
                    "name": x.username,
                    "has_bio": bool(x.description),
                    "has_link": False,
                    "has_image": bool(x.profile_image_url),
                }
            )
    if "youtube" in payload.platforms:
        yt_rows = (
            (
                await db.execute(
                    select(YouTubeChannel)
                    .join(
                        YouTubeBusinessMapping,
                        YouTubeBusinessMapping.channel_db_id == YouTubeChannel.id,
                    )
                    .where(
                        YouTubeChannel.organization_id == ctx.organization.id,
                        YouTubeBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for yt in yt_rows:
            discovered_profiles.append(
                {
                    "platform": "youtube",
                    "ref": yt.channel_id,
                    "name": yt.title,
                    "has_bio": bool(yt.description),
                    "has_link": bool(yt.custom_url),
                    "has_image": bool(yt.thumbnail_url),
                }
            )
    if "pinterest" in payload.platforms:
        pin_rows = (
            (
                await db.execute(
                    select(PinterestAccount)
                    .join(
                        PinterestBusinessMapping,
                        PinterestBusinessMapping.pinterest_account_db_id == PinterestAccount.id,
                    )
                    .where(
                        PinterestAccount.organization_id == ctx.organization.id,
                        PinterestBusinessMapping.business_id == biz.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for pin in pin_rows:
            discovered_profiles.append(
                {
                    "platform": "pinterest",
                    "ref": pin.username,
                    "name": pin.business_name or pin.username,
                    "has_bio": bool(pin.about),
                    "has_link": bool(pin.website_url),
                    "has_image": bool(pin.profile_image),
                }
            )

    # Always emit explicit per-requested-platform evaluation if no accounts connected yet
    connected_platforms = {p["platform"] for p in discovered_profiles}
    for plat in payload.platforms:
        if plat not in connected_platforms:
            discovered_profiles.append(
                {
                    "platform": plat,
                    "ref": "unconnected",
                    "name": f"{biz.name} ({plat} — Not Connected)",
                    "has_bio": False,
                    "has_link": False,
                    "has_image": False,
                    "not_connected": True,
                }
            )

    created_reports: list[SeoSocialOptimizationReport] = []
    for prof in discovered_profiles:
        checks = [prof["has_bio"], prof["has_link"], prof["has_image"]]
        completeness = (
            0 if prof.get("not_connected") else round((sum(1 for c in checks if c) / 3) * 100)
        )
        bio_recs: list[str] = []
        if prof.get("not_connected"):
            bio_recs.append(
                f"Connect your {prof['platform']} business account in Connected Accounts to audit live profile metadata."
            )
        else:
            if not prof["has_bio"]:
                bio_recs.append(
                    "Add a keyword-aligned bio/about description summarizing your core value proposition and location."
                )
            if not prof["has_link"]:
                bio_recs.append(
                    "Add your canonical HTTPS website URL with UTM tracking parameters."
                )
            if not prof["has_image"]:
                bio_recs.append(
                    "Upload a high-resolution brand logo matching your Business Brand Profile."
                )
        hashtags, media_recs, link_opt = _evaluate_caption_and_links(
            platform=prof["platform"], caption=payload.sample_caption, target_url=payload.target_url
        )
        discoverability = round((completeness * 0.5) + (consistency_score * 0.5))
        report = SeoSocialOptimizationReport(
            organization_id=ctx.organization.id,
            business_id=biz.id,
            platform=prof["platform"],
            account_ref=prof["ref"],
            account_name=prof["name"],
            profile_completeness_score=completeness,
            publishing_consistency_score=consistency_score,
            discoverability_score=discoverability,
            posts_last_30d=schedules_count,
            bio_recommendations_json=bio_recs,
            hashtag_suggestions_json=hashtags,
            media_recommendations_json=media_recs,
            link_optimization_json=link_opt,
            findings_json=[{"type": "bio", "message": m} for m in bio_recs],
        )
        db.add(report)
        created_reports.append(report)

    await db.flush()
    return created_reports


async def list_smo_reports(
    db: AsyncSession, *, ctx: TenantContext, business_id: uuid.UUID | None = None
) -> list[SeoSocialOptimizationReport]:
    stmt = select(SeoSocialOptimizationReport).where(
        SeoSocialOptimizationReport.organization_id == ctx.organization.id
    )
    if business_id is not None:
        await authorize_business_access(db, ctx, business_id, Permission.SEO_VIEW.value)
        stmt = stmt.where(SeoSocialOptimizationReport.business_id == business_id)
    return list(
        (await db.execute(stmt.order_by(desc(SeoSocialOptimizationReport.created_at)).limit(50)))
        .scalars()
        .all()
    )


# ── AI-Assisted SEO & SMO Content Optimization ────────────────────────────────


async def generate_seo_ai_optimization(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoAiOptimizeRequestDTO
) -> dict[str, Any]:
    await get_business(db, payload.business_id, organization_id=ctx.organization.id)
    await authorize_business_access(db, ctx, payload.business_id, Permission.SEO_AI_OPTIMIZE.value)

    settings_row = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    if not settings_row.ai_optimization_enabled:
        raise EntitlementDeniedException(
            code="FEATURE_DISABLED",
            message="AI SEO optimization is disabled in SEO Settings for this organization.",
            feature_key="seo.ai_optimizations.monthly",
        )

    await seed_ai_catalog(db)
    reservation = await reserve_quota(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.ai_optimizations.monthly",
        units=1,
    )

    try:
        brand_ctx = await assemble_brand_context(
            db,
            tenant_context=ctx,
            business_id=payload.business_id,
            location_id=payload.location_id,
        )
        kw_list = list(payload.keywords)
        if payload.keyword_group_id:
            grp_kws = (
                (
                    await db.execute(
                        select(SeoKeyword.keyword_text).where(
                            SeoKeyword.organization_id == ctx.organization.id,
                            SeoKeyword.keyword_group_id == payload.keyword_group_id,
                            SeoKeyword.is_deleted.is_(False),
                        )
                    )
                )
                .scalars()
                .all()
            )
            kw_list = list(dict.fromkeys(kw_list + list(grp_kws)))

        prompt = (
            f"Task: {payload.content_type}\n"
            f"Business: {brand_ctx.business_name}\n"
            f"Brand Voice: {brand_ctx.voice_preset} | Tone: {brand_ctx.communication_style or 'Clear, trustworthy'}\n"
            f"Platform: {payload.platform}\n"
            f"Target Audience: {payload.audience or brand_ctx.target_audience or 'General customers'}\n"
            f"Target Keywords: {', '.join(kw_list) if kw_list else 'None specified'}\n"
            f"Source URL: {payload.source_url or 'N/A'}\n"
            f"Source Content: {(payload.source_text or '')[:2000]}\n"
            "Return concise, structured SEO/SMO recommendations (title, meta description, headings, "
            "FAQs, internal link ideas, or social caption) as an editable draft requiring human approval."
        )
        ai_res, trail = await execute_text_with_failover(
            db,
            organization_id=ctx.organization.id,
            request=AiGenerationRequest(
                model_key="gemini-2.5-pro",
                system_instructions="You are an enterprise SEO & SMO strategist. Never invent search rankings or traffic claims.",
                user_prompt=prompt,
                temperature=0.4,
                max_output_tokens=1200,
                response_format="JSON",
                metadata={"module": "seo", "content_type": payload.content_type},
            ),
        )
        if reservation:
            await confirm_usage(
                db,
                reservation_id=reservation.id,
                actual_units=1,
                organization_id=ctx.organization.id,
            )

        db.add(
            AiUsageRecord(
                organization_id=ctx.organization.id,
                business_id=payload.business_id,
                actor_user_id=ctx.user.id if ctx.user else None,
                reservation_id=reservation.id if reservation else None,
                provider_key=ai_res.provider_key,
                model_key=ai_res.model_key,
                modality="TEXT",
                operation_type=f"SEO_{payload.content_type}",
                prompt_tokens=ai_res.prompt_tokens,
                completion_tokens=ai_res.completion_tokens,
                total_tokens=ai_res.total_tokens,
                estimated_cost_usd=None,
                cost_configured=False,
                status="SETTLED",
                is_sandbox=ai_res.is_sandbox,
                metadata_json={"module": "seo", "content_type": payload.content_type},
            )
        )
        readability = analyze_readability(payload.source_text or ai_res.text)
        await db.flush()
        return {
            "content_type": payload.content_type,
            "requires_human_approval": True,
            "is_editable_draft": True,
            "provider_key": ai_res.provider_key,
            "model_key": ai_res.model_key,
            "is_sandbox": ai_res.is_sandbox,
            "generated_text": ai_res.text,
            "structured_output": ai_res.structured_json or {},
            "readability": readability,
            "keywords_used": kw_list,
            "failover_trail": trail,
            "tokens_used": ai_res.total_tokens,
        }
    except Exception:
        if reservation:
            await release_reservation(
                db, reservation_id=reservation.id, organization_id=ctx.organization.id
            )
        raise


async def fetch_landing_page_signals_for_cro(
    url: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Fetches a public landing page safely (SSRF-hardened) and extracts CRO signals."""
    try:
        page = await fetch_single_landing_page(url, transport=transport)
    except SSRFBlockedException as exc:
        raise ValidationException(
            message=exc.message,
            code="SSRF_BLOCKED",
            details={"url": url},
        ) from exc
    except ValueError as exc:
        raise ValidationException(
            message=str(exc),
            code="LANDING_PAGE_FETCH_FAILED",
            details={"url": url},
        ) from exc
    except httpx.HTTPError as exc:
        raise ValidationException(
            message=f"Failed to fetch landing page: {exc}",
            code="LANDING_PAGE_FETCH_FAILED",
            details={"url": url},
        ) from exc

    signals = extract_landing_page_cro_signals(page.html, page.final_url)
    return {
        "url": page.url,
        "final_url": page.final_url,
        "status_code": page.status_code,
        "response_time_ms": page.response_time_ms,
        "signals": signals,
    }


async def run_landing_page_cro_audit(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    business_id: uuid.UUID,
    fetched_page: dict[str, Any],
    website_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    target_audience: str | None = None,
    conversion_goal: str | None = None,
    provider_key: str = "openai",
    model_key: str = "gpt-4o",
    save_recommendations: bool = False,
) -> dict[str, Any]:
    """Runs OpenAI-first CRO audit + 10 optimization tips on fetched landing page signals."""
    await get_business(db, business_id, organization_id=ctx.organization.id)
    await authorize_business_access(db, ctx, business_id, Permission.SEO_AI_OPTIMIZE.value)

    if website_id is not None:
        await get_seo_website(db, website_id, organization_id=ctx.organization.id)

    settings_row = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    if not settings_row.ai_optimization_enabled:
        raise EntitlementDeniedException(
            code="FEATURE_DISABLED",
            message="AI SEO optimization is disabled in SEO Settings for this organization.",
            feature_key="seo.ai_optimizations.monthly",
        )

    await seed_ai_catalog(db)
    reservation = await reserve_quota(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.ai_optimizations.monthly",
        units=1,
    )

    signals: dict[str, Any] = dict(fetched_page.get("signals") or {})
    final_url = str(fetched_page.get("final_url") or fetched_page.get("url") or "")
    try:
        brand_ctx = await assemble_brand_context(
            db,
            tenant_context=ctx,
            business_id=business_id,
            location_id=location_id,
        )
        prompt = (
            f"Audit this landing page for Conversion Rate Optimization (CRO) and return JSON.\n"
            f"URL: {final_url}\n"
            f"Business: {brand_ctx.business_name}\n"
            f"Target Audience: {target_audience or brand_ctx.target_audience or 'Prospective customers'}\n"
            f"Conversion Goal: {conversion_goal or 'Maximize qualified signups / demo requests / leads'}\n"
            f"Page Title: {signals.get('title') or 'Missing'}\n"
            f"Meta Description: {signals.get('meta_description') or 'Missing'}\n"
            f"H1 Headings: {signals.get('h1') or []}\n"
            f"H2 Headings: {signals.get('h2') or []}\n"
            f"Detected CTAs/Buttons: {signals.get('cta_texts') or []}\n"
            f"Forms: {signals.get('form_count', 0)} (inputs: {signals.get('form_field_count', 0)})\n"
            f"Word Count: {signals.get('word_count', 0)} | Images missing alt: {signals.get('images_missing_alt', 0)}\n"
            f"Page Copy Excerpt:\n{str(signals.get('body_text_excerpt') or '')[:4500]}\n\n"
            "Return valid JSON with exact keys:\n"
            "- overall_score (integer 0-100)\n"
            "- dimension_scores (object with integer 0-100 keys: value_proposition, messaging_clarity, "
            "cta_effectiveness, trust_and_social_proof, friction_and_ux)\n"
            "- roast_summary (string: candid, specific critique of what hurts conversions right now)\n"
            "- strengths (array of 3-4 concise strings)\n"
            "- critical_blockers (array of 3-4 concise strings)\n"
            "- optimization_tips (array of exactly 10 objects, each with: rank (1..10), category, "
            "impact ('HIGH'|'MEDIUM'|'LOW'), title, current_issue, recommended_fix, copy_rewrite)"
        )
        ai_res, trail = await execute_text_with_failover(
            db,
            organization_id=ctx.organization.id,
            preferred_provider_key=provider_key or "openai",
            request=AiGenerationRequest(
                model_key=model_key or "gpt-4o",
                system_instructions=(
                    "You are an elite Conversion Rate Optimization (CRO) & landing page strategist. "
                    "Be candid, specific to the actual page copy/CTAs provided, and return strictly valid JSON."
                ),
                user_prompt=prompt,
                temperature=0.4,
                max_output_tokens=2200,
                response_format="JSON",
                metadata={
                    "module": "seo",
                    "operation_type": "LANDING_PAGE_CRO_AUDIT",
                    "business_name": brand_ctx.business_name,
                    "url": final_url,
                },
            ),
        )
        if reservation:
            await confirm_usage(
                db,
                reservation_id=reservation.id,
                actual_units=1,
                organization_id=ctx.organization.id,
            )

        db.add(
            AiUsageRecord(
                organization_id=ctx.organization.id,
                business_id=business_id,
                actor_user_id=ctx.user.id if ctx.user else None,
                reservation_id=reservation.id if reservation else None,
                provider_key=ai_res.provider_key,
                model_key=ai_res.model_key,
                modality="TEXT",
                operation_type="LANDING_PAGE_CRO_AUDIT",
                prompt_tokens=ai_res.prompt_tokens,
                completion_tokens=ai_res.completion_tokens,
                total_tokens=ai_res.total_tokens,
                estimated_cost_usd=None,
                cost_configured=False,
                status="SETTLED",
                is_sandbox=ai_res.is_sandbox,
                metadata_json={"module": "seo", "url": final_url},
            )
        )

        struct = dict(ai_res.structured_json or {})
        raw_tips = list(struct.get("optimization_tips") or [])
        normalized_tips: list[dict[str, Any]] = []
        for idx, tip in enumerate(raw_tips[:10], start=1):
            if not isinstance(tip, dict):
                continue
            impact = str(tip.get("impact") or "MEDIUM").upper()
            if impact not in ("HIGH", "MEDIUM", "LOW"):
                impact = "MEDIUM"
            normalized_tips.append(
                {
                    "rank": int(tip.get("rank") or idx),
                    "category": str(tip.get("category") or "CRO"),
                    "impact": impact,
                    "title": str(tip.get("title") or f"Optimization Tip {idx}"),
                    "current_issue": str(tip.get("current_issue") or ""),
                    "recommended_fix": str(tip.get("recommended_fix") or ""),
                    "copy_rewrite": str(tip.get("copy_rewrite"))
                    if tip.get("copy_rewrite")
                    else None,
                }
            )

        saved_ids: list[uuid.UUID] = []
        if save_recommendations:
            for tip in normalized_tips:
                fp = hashlib.sha256(
                    f"{ctx.organization.id}:{final_url}:{tip['rank']}:{tip['title']}".encode()
                ).hexdigest()[:40]
                rec = await _upsert_recommendation(
                    db,
                    organization_id=ctx.organization.id,
                    website_id=website_id,
                    business_id=business_id,
                    source="LANDING_PAGE_CRO",
                    affected_resource=final_url[:500],
                    title=tip["title"][:240],
                    description=f"[{tip['category']}] {tip['current_issue']}".strip()[:2000],
                    priority=tip["impact"],
                    evidence={"copy_rewrite": tip["copy_rewrite"], "rank": tip["rank"]},
                    suggested_action=tip["recommended_fix"][:2000],
                    dedup_fingerprint=fp,
                )
                saved_ids.append(rec.id)

        await db.flush()
        return {
            "url": str(fetched_page.get("url") or final_url),
            "final_url": final_url,
            "status_code": int(fetched_page.get("status_code") or 200),
            "response_time_ms": int(fetched_page.get("response_time_ms") or 0),
            "provider_key": ai_res.provider_key,
            "model_key": ai_res.model_key,
            "is_sandbox": ai_res.is_sandbox,
            "tokens_used": ai_res.total_tokens,
            "failover_trail": trail,
            "overall_score": int(struct.get("overall_score") or 0),
            "dimension_scores": {
                str(k): int(v) for k, v in dict(struct.get("dimension_scores") or {}).items()
            },
            "roast_summary": str(struct.get("roast_summary") or ai_res.text[:1000]),
            "strengths": [str(s) for s in list(struct.get("strengths") or [])],
            "critical_blockers": [str(b) for b in list(struct.get("critical_blockers") or [])],
            "optimization_tips": normalized_tips,
            "page_signals": signals,
            "saved_recommendation_ids": saved_ids,
        }
    except Exception:
        if reservation:
            await release_reservation(
                db, reservation_id=reservation.id, organization_id=ctx.organization.id
            )
        raise


async def analyze_landing_page_cro(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: LandingPageCroAnalyzeRequestDTO,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """End-to-end SSRF-safe landing page fetch + OpenAI CRO audit."""
    fetched = await fetch_landing_page_signals_for_cro(payload.url, transport=transport)
    return await run_landing_page_cro_audit(
        db,
        ctx=ctx,
        business_id=payload.business_id,
        fetched_page=fetched,
        website_id=payload.website_id,
        location_id=payload.location_id,
        target_audience=payload.target_audience,
        conversion_goal=payload.conversion_goal,
        provider_key=payload.provider_key,
        model_key=payload.model_key,
        save_recommendations=payload.save_recommendations,
    )


# ── Centralized SEO & SMO Dashboard ───────────────────────────────────────────


async def get_seo_dashboard(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    preset: str = "last_30d",
    start_date: date | None = None,
    end_date: date | None = None,
    timezone_name: str = "UTC",
    website_id: uuid.UUID | None = None,
    domain: str | None = None,
    location_id: uuid.UUID | None = None,
    platform: str | None = None,
    keyword_group_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    window = resolve_date_window(
        preset=preset,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )

    site_stmt = select(SeoWebsite).where(
        SeoWebsite.organization_id == ctx.organization.id,
        SeoWebsite.is_deleted.is_(False),
    )
    if website_id:
        site_stmt = site_stmt.where(SeoWebsite.id == website_id)
    if domain:
        site_stmt = site_stmt.where(SeoWebsite.primary_domain == domain.strip().lower())
    if location_id:
        site_stmt = site_stmt.where(SeoWebsite.location_id == location_id)
    if ctx.is_agency_delegate and ctx.restricted_business_ids:
        site_stmt = site_stmt.where(
            SeoWebsite.business_id.in_([uuid.UUID(str(b)) for b in ctx.restricted_business_ids])
        )

    websites = list((await db.execute(site_stmt)).scalars().all())
    site_ids = [w.id for w in websites]

    audits_completed = int(
        (
            await db.execute(
                select(func.count(SeoAuditJob.id)).where(
                    SeoAuditJob.organization_id == ctx.organization.id,
                    SeoAuditJob.status == "COMPLETED",
                    *([SeoAuditJob.website_id.in_(site_ids)] if website_id or domain else []),
                )
            )
        ).scalar_one()
        or 0
    )
    critical_issues = int(
        (
            await db.execute(
                select(func.count(SeoIssue.id)).where(
                    SeoIssue.organization_id == ctx.organization.id,
                    SeoIssue.severity == "CRITICAL",
                    *([SeoIssue.website_id.in_(site_ids)] if website_id or domain else []),
                )
            )
        ).scalar_one()
        or 0
    )
    resolved_recs = int(
        (
            await db.execute(
                select(func.count(SeoRecommendation.id)).where(
                    SeoRecommendation.organization_id == ctx.organization.id,
                    SeoRecommendation.status == "RESOLVED",
                )
            )
        ).scalar_one()
        or 0
    )
    open_recs = int(
        (
            await db.execute(
                select(func.count(SeoRecommendation.id)).where(
                    SeoRecommendation.organization_id == ctx.organization.id,
                    SeoRecommendation.status.in_(["OPEN", "IN_PROGRESS"]),
                )
            )
        ).scalar_one()
        or 0
    )

    kw_stmt = select(SeoKeyword).where(
        SeoKeyword.organization_id == ctx.organization.id,
        SeoKeyword.is_deleted.is_(False),
    )
    if website_id:
        kw_stmt = kw_stmt.where(SeoKeyword.website_id == website_id)
    if keyword_group_id:
        kw_stmt = kw_stmt.where(SeoKeyword.keyword_group_id == keyword_group_id)
    if location_id:
        kw_stmt = kw_stmt.where(SeoKeyword.location_id == location_id)
    keywords = list((await db.execute(kw_stmt)).scalars().all())

    measured_kws = [k for k in keywords if k.latest_impressions is not None]
    gsc_conn = await _find_gsc_connection(db, organization_id=ctx.organization.id)

    if measured_kws:
        search_impressions: int | None = sum(int(k.latest_impressions or 0) for k in measured_kws)
        search_clicks: int | None = sum(int(k.latest_clicks or 0) for k in measured_kws)
        ctr: float | None = (
            round((search_clicks / search_impressions) * 100, 2)
            if search_impressions and search_impressions > 0
            else 0.0
        )
        pos_vals = [
            float(k.latest_avg_position) for k in measured_kws if k.latest_avg_position is not None
        ]
        avg_position: float | None = round(sum(pos_vals) / len(pos_vals), 2) if pos_vals else None
        search_status = "AVAILABLE"
    elif gsc_conn is not None:
        search_impressions = 0
        search_clicks = 0
        ctr = 0.0
        avg_position = None
        search_status = "ACTUAL_ZERO"
    else:
        search_impressions = None
        search_clicks = None
        ctr = None
        avg_position = None
        search_status = "NOT_CONNECTED"

    # GA4 organic sessions / conversions (from existing GA4 metric records if connected)
    ga4_maps = list(
        (
            await db.execute(
                select(GoogleAnalyticsBusinessMapping).where(
                    GoogleAnalyticsBusinessMapping.organization_id == ctx.organization.id,
                    GoogleAnalyticsBusinessMapping.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    ga4_records = list(
        (
            await db.execute(
                select(GoogleAnalyticsMetricRecord).where(
                    GoogleAnalyticsMetricRecord.organization_id == ctx.organization.id,
                    GoogleAnalyticsMetricRecord.reporting_period_end
                    >= datetime.combine(
                        window.start_date, datetime.min.time(), tzinfo=timezone.utc
                    ),
                    GoogleAnalyticsMetricRecord.reporting_period_start
                    <= datetime.combine(window.end_date, datetime.max.time(), tzinfo=timezone.utc),
                )
            )
        )
        .scalars()
        .all()
    )
    if ga4_records:
        organic_sessions = sum(
            int(r.metric_value or 0)
            for r in ga4_records
            if r.metric_name in ("sessions", "organicSessions")
        )
        organic_conversions = sum(
            int(r.metric_value or 0)
            for r in ga4_records
            if r.metric_name in ("keyEvents", "conversions")
        )
        ga4_status = "AVAILABLE"
    elif ga4_maps:
        organic_sessions = 0
        organic_conversions = 0
        ga4_status = "ACTUAL_ZERO"
    else:
        organic_sessions = None
        organic_conversions = None
        ga4_status = "NOT_CONNECTED"

    smo_stmt = select(SeoSocialOptimizationReport).where(
        SeoSocialOptimizationReport.organization_id == ctx.organization.id
    )
    if platform:
        smo_stmt = smo_stmt.where(SeoSocialOptimizationReport.platform == platform)
    smo_rows = list((await db.execute(smo_stmt)).scalars().all())
    social_health_avg: int | None = (
        round(sum(r.discoverability_score for r in smo_rows) / len(smo_rows)) if smo_rows else None
    )

    avg_site_health: int | None = (
        round(
            sum(w.latest_health_score for w in websites if w.latest_health_score is not None)
            / max(len([w for w in websites if w.latest_health_score is not None]), 1)
        )
        if any(w.latest_health_score is not None for w in websites)
        else None
    )

    return {
        "period": {
            "preset": preset,
            "start_date": window.start_date.isoformat(),
            "end_date": window.end_date.isoformat(),
            "previous_start_date": window.prev_start_date.isoformat()
            if window.prev_start_date
            else None,
            "previous_end_date": window.prev_end_date.isoformat() if window.prev_end_date else None,
            "timezone_name": window.timezone_name,
        },
        "kpis": {
            "websites_monitored": len(websites),
            "audits_completed": audits_completed,
            "avg_site_health_score": avg_site_health,
            "critical_issues": critical_issues,
            "resolved_issues": resolved_recs,
            "open_recommendations": open_recs,
            "keywords_tracked": len(keywords),
            "search_impressions": search_impressions,
            "search_clicks": search_clicks,
            "search_ctr_pct": ctr,
            "avg_search_position": avg_position,
            "search_availability_status": search_status,
            "organic_sessions": organic_sessions,
            "organic_conversions": organic_conversions,
            "ga4_availability_status": ga4_status,
            "social_profile_health_score": social_health_avg,
            "social_availability_status": "AVAILABLE" if smo_rows else "NOT_SYNCHRONIZED",
        },
        "score_disclaimer": "Site health and SMO scores are DAMCO heuristic indicators, not official Google or social platform ranking scores.",
    }
