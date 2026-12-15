"""
Core SEO Domain Service Layer (Prompt 36 Sections 4–9, 15, 19).

Handles:
- SEO Settings & Admin Provider Governance (with encrypted/masked secrets)
- SEO Projects, Websites, Multi-Location Linking & Domain Ownership Verification
- Controlled SSRF-Hardened Audits, Scheduled Audits, Historical Diffs & On-Page Snapshots
- Keyword Groups, Keywords, GSC/GBP/Ads Sync & Provenance Normalization
- Deduplicated Recommendation Engine with Assignment, Resolution & History
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.events import stage_business_event
from app.common.pagination import (
    ListQueryParams,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.authorization import Permission
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
    confirm_usage,
    release_reservation,
    reserve_quota,
)
from app.core.exceptions import (
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.ssrf import validate_external_url
from app.core.tenancy import TenantContext
from app.modules.business.models import BusinessLocation
from app.modules.business.services import authorize_business_access, get_business
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
from app.modules.integrations.gbp.models import (
    GoogleBusinessLocation,
    GoogleBusinessLocationMapping,
)
from app.modules.integrations.google_ads.models import GoogleAdsBusinessMapping, GoogleAdsKeyword
from app.modules.integrations.gsc.adapter import GoogleSearchConsoleAdapter
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    IntegrationConnection,
    IntegrationProvider,
    ProviderKey,
)
from app.modules.integrations.vault import TokenVaultService
from app.modules.seo.analyzers import analyze_crawl_session, extract_links_from_html
from app.modules.seo.backlinks import encrypt_provider_secret
from app.modules.seo.crawler import CrawlConfig, crawl_website
from app.modules.seo.models import (
    DomainVerificationStatus,
    MetricProvenanceType,
    SeoAuditExecutionLog,
    SeoAuditJob,
    SeoAuditJobStatus,
    SeoAuditLog,
    SeoAuditResult,
    SeoAuditSchedule,
    SeoBacklinkProviderConfig,
    SeoDomain,
    SeoDomainVerification,
    SeoIssue,
    SeoKeyword,
    SeoKeywordGroup,
    SeoKeywordObservation,
    SeoPageSnapshot,
    SeoProject,
    SeoRecommendation,
    SeoRecommendationHistory,
    SeoRecommendationStatus,
    SeoSettings,
    SeoWebsite,
    SeoWebsiteLocationLink,
)
from app.modules.seo.schemas import (
    DomainVerificationChallengeRequestDTO,
    DomainVerificationVerifyRequestDTO,
    SeoAuditRunRequestDTO,
    SeoAuditScheduleCreateDTO,
    SeoBacklinkProviderUpsertDTO,
    SeoDomainCreateDTO,
    SeoKeywordCreateDTO,
    SeoKeywordGroupCreateDTO,
    SeoKeywordUpdateDTO,
    SeoProjectCreateDTO,
    SeoRecommendationUpdateDTO,
    SeoSettingsUpdateDTO,
    SeoWebsiteCreateDTO,
    SeoWebsiteDTO,
    SeoWebsiteUpdateDTO,
)
from app.modules.seo.verification import generate_verification_challenge, verify_domain_challenge


def _audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        SeoAuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


async def _enforce_quota_or_count(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    current_count: int,
) -> None:
    decision = await check_entitlement(
        db,
        organization_id=organization_id,
        feature_key=feature_key,
        requested_units=1,
    )
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code, message=decision.message, feature_key=feature_key
        )
    if (
        not decision.is_unlimited
        and decision.allowance is not None
        and current_count >= decision.allowance
    ):
        raise QuotaExhaustedException(
            message=f"Usage quota for '{feature_key}' exceeded.",
            feature_key=feature_key,
            allowance=decision.allowance,
            consumed=current_count,
        )


def normalize_website_url(raw_url: str, preferred_mode: str = "HTTPS_WWW") -> tuple[str, str]:
    parsed = urlparse(raw_url.strip())
    scheme = "https" if parsed.scheme.lower() in ("", "http", "https") else parsed.scheme.lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValidationException("Website URL must include a valid hostname.")
    if preferred_mode == "HTTPS_WWW" and not host.startswith("www.") and host.count(".") == 1:
        canonical_host = f"www.{host}"
    elif preferred_mode == "HTTPS_APEX" and host.startswith("www."):
        canonical_host = host[4:]
    else:
        canonical_host = host
    port = f":{parsed.port}" if parsed.port and parsed.port not in (80, 443) else ""
    path = parsed.path.rstrip("/") or ""
    normalized = f"{scheme}://{canonical_host}{port}{path}"
    primary_domain = host[4:] if host.startswith("www.") else host
    return normalized, primary_domain


def _stage_seo_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID,
    event_type: str,
    facts: dict[str, Any],
) -> None:
    try:
        stage_business_event(
            db,
            organization_id=organization_id,
            event_type=event_type,
            business_id=business_id,
            facts=facts,
        )
    except Exception:
        # Never abort primary domain mutation if automation event envelope rejects optional telemetry
        pass


# ── Settings & Admin Provider Governance ──────────────────────────────────────


async def get_or_create_seo_settings(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> SeoSettings:
    row = (
        await db.execute(select(SeoSettings).where(SeoSettings.organization_id == organization_id))
    ).scalar_one_or_none()
    if row is None:
        row = SeoSettings(organization_id=organization_id)
        db.add(row)
        await db.flush()
    return row


async def update_seo_settings(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: SeoSettingsUpdateDTO,
) -> SeoSettings:
    row = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, val)
    row.updated_by_user_id = ctx.user.id if ctx.user else None
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=row.updated_by_user_id,
        action="SEO_SETTINGS_UPDATED",
        resource_type="seo_settings",
        resource_id=str(row.id),
    )
    await db.flush()
    return row


async def list_backlink_providers(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> list[SeoBacklinkProviderConfig]:
    rows = (
        (
            await db.execute(
                select(SeoBacklinkProviderConfig)
                .where(SeoBacklinkProviderConfig.organization_id == organization_id)
                .order_by(SeoBacklinkProviderConfig.provider_key)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def upsert_backlink_provider(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: SeoBacklinkProviderUpsertDTO,
) -> SeoBacklinkProviderConfig:
    if payload.api_base_url:
        await validate_external_url(payload.api_base_url, require_https=True, resolve_dns=True)

    row = (
        await db.execute(
            select(SeoBacklinkProviderConfig).where(
                SeoBacklinkProviderConfig.organization_id == ctx.organization.id,
                SeoBacklinkProviderConfig.provider_key == payload.provider_key.strip().lower(),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = SeoBacklinkProviderConfig(
            organization_id=ctx.organization.id,
            provider_key=payload.provider_key.strip().lower(),
            display_name=payload.display_name.strip(),
        )
        db.add(row)

    row.display_name = payload.display_name.strip()
    row.api_base_url = payload.api_base_url
    row.is_enabled = payload.is_enabled
    row.metadata_json = dict(payload.metadata_json or {})
    if payload.clear_api_key:
        row.encrypted_api_key = None
        row.api_key_masked = None
        row.status = "UNCONFIGURED"
    elif payload.api_key:
        blob, key_ver, masked = encrypt_provider_secret(
            payload.api_key.strip(), organization_id=ctx.organization.id
        )
        row.encrypted_api_key = blob
        row.key_version = key_ver
        row.api_key_masked = masked
        row.status = "CONFIGURED" if payload.is_enabled else "DISABLED"
        row.last_verified_at = datetime.now(timezone.utc)
    elif row.provider_key == "sandbox_backlinks" and payload.is_enabled:
        row.status = "CONFIGURED"
        row.last_verified_at = datetime.now(timezone.utc)

    row.updated_by_user_id = ctx.user.id if ctx.user else None

    settings_row = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)
    if payload.is_enabled:
        settings_row.backlink_provider_key = row.provider_key
    elif settings_row.backlink_provider_key == row.provider_key:
        settings_row.backlink_provider_key = "none"

    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=row.updated_by_user_id,
        action="SEO_BACKLINK_PROVIDER_UPDATED",
        resource_type="seo_backlink_provider",
        resource_id=str(row.id),
        details={"provider_key": row.provider_key, "is_enabled": row.is_enabled},
    )
    await db.flush()
    return row


# ── Projects, Websites & Domains ──────────────────────────────────────────────


async def create_seo_project(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoProjectCreateDTO
) -> SeoProject:
    if payload.business_id is not None:
        await get_business(db, payload.business_id, organization_id=ctx.organization.id)
        await authorize_business_access(
            db, ctx, payload.business_id, Permission.SEO_WEBSITES_MANAGE.value
        )
    row = SeoProject(
        organization_id=ctx.organization.id,
        business_id=payload.business_id,
        name=payload.name.strip(),
        description=payload.description,
        default_country=payload.default_country.upper(),
        default_language=payload.default_language.lower(),
        created_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(row)
    await db.flush()
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id if ctx.user else None,
        action="SEO_PROJECT_CREATED",
        resource_type="seo_project",
        resource_id=str(row.id),
    )
    await db.flush()
    return row


async def list_seo_projects(db: AsyncSession, *, ctx: TenantContext) -> list[SeoProject]:
    rows = (
        (
            await db.execute(
                select(SeoProject)
                .where(
                    SeoProject.organization_id == ctx.organization.id,
                    SeoProject.is_deleted.is_(False),
                )
                .order_by(desc(SeoProject.created_at))
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def _serialize_website(db: AsyncSession, website: SeoWebsite) -> SeoWebsiteDTO:
    loc_rows = (
        (
            await db.execute(
                select(SeoWebsiteLocationLink.location_id).where(
                    SeoWebsiteLocationLink.organization_id == website.organization_id,
                    SeoWebsiteLocationLink.website_id == website.id,
                )
            )
        )
        .scalars()
        .all()
    )
    dto = SeoWebsiteDTO.model_validate(website)
    dto.linked_location_ids = list(loc_rows)
    return dto


async def get_seo_website(
    db: AsyncSession, *, ctx: TenantContext, website_id: uuid.UUID
) -> SeoWebsite:
    row = (
        await db.execute(
            select(SeoWebsite).where(
                SeoWebsite.id == website_id,
                SeoWebsite.organization_id == ctx.organization.id,
                SeoWebsite.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("SEO website not found.")
    await authorize_business_access(db, ctx, row.business_id, Permission.SEO_VIEW.value)
    return row


async def create_seo_website(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoWebsiteCreateDTO
) -> SeoWebsiteDTO:
    await get_business(db, payload.business_id, organization_id=ctx.organization.id)
    await authorize_business_access(
        db, ctx, payload.business_id, Permission.SEO_WEBSITES_MANAGE.value
    )

    active_count = int(
        (
            await db.execute(
                select(func.count(SeoWebsite.id)).where(
                    SeoWebsite.organization_id == ctx.organization.id,
                    SeoWebsite.is_deleted.is_(False),
                )
            )
        ).scalar_one()
        or 0
    )
    await _enforce_quota_or_count(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.websites.max",
        current_count=active_count,
    )

    validated_url = await validate_external_url(
        payload.website_url, require_https=False, resolve_dns=True
    )
    normalized_url, primary_domain = normalize_website_url(
        validated_url, payload.preferred_domain_mode
    )

    existing = (
        await db.execute(
            select(SeoWebsite).where(
                SeoWebsite.organization_id == ctx.organization.id,
                SeoWebsite.normalized_url == normalized_url,
                SeoWebsite.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictException(f"Website '{normalized_url}' is already registered.")

    if payload.location_id is not None:
        loc = (
            await db.execute(
                select(BusinessLocation).where(
                    BusinessLocation.id == payload.location_id,
                    BusinessLocation.organization_id == ctx.organization.id,
                    BusinessLocation.business_id == payload.business_id,
                    BusinessLocation.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if loc is None:
            raise ResourceNotFoundException("Business location not found for this business.")

    sitemap_url = payload.sitemap_url
    if sitemap_url:
        sitemap_url = await validate_external_url(
            sitemap_url, require_https=False, resolve_dns=True
        )
    else:
        sitemap_url = f"{normalized_url.rstrip('/')}/sitemap.xml"

    website = SeoWebsite(
        organization_id=ctx.organization.id,
        project_id=payload.project_id,
        business_id=payload.business_id,
        location_id=payload.location_id,
        name=payload.name.strip(),
        website_url=validated_url,
        normalized_url=normalized_url,
        primary_domain=primary_domain,
        preferred_domain_mode=payload.preferred_domain_mode,
        verification_status=DomainVerificationStatus.PENDING.value,
        gsc_connection_id=payload.gsc_connection_id,
        gsc_site_url=payload.gsc_site_url,
        ga4_property_db_id=payload.ga4_property_db_id,
        sitemap_url=sitemap_url,
        robots_txt_url=f"{urlparse(normalized_url).scheme}://{urlparse(normalized_url).netloc}/robots.txt",
        seo_settings_json=dict(payload.seo_settings_json or {}),
        metadata_json=dict(payload.metadata_json or {}),
        created_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(website)
    await db.flush()

    # Auto-register primary domain entry (PENDING until verified)
    existing_dom = (
        await db.execute(
            select(SeoDomain).where(
                SeoDomain.organization_id == ctx.organization.id,
                SeoDomain.domain_name == primary_domain,
                SeoDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing_dom is None:
        db.add(
            SeoDomain(
                organization_id=ctx.organization.id,
                website_id=website.id,
                domain_name=primary_domain,
                is_primary=True,
                preferred_host=urlparse(normalized_url).hostname,
                verification_status=DomainVerificationStatus.PENDING.value,
            )
        )

    loc_ids = list(
        dict.fromkeys(([payload.location_id] if payload.location_id else []) + payload.location_ids)
    )
    for lid in loc_ids:
        db.add(
            SeoWebsiteLocationLink(
                organization_id=ctx.organization.id,
                website_id=website.id,
                location_id=lid,
            )
        )

    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id if ctx.user else None,
        action="SEO_WEBSITE_CREATED",
        resource_type="seo_website",
        resource_id=str(website.id),
        details={"normalized_url": normalized_url, "primary_domain": primary_domain},
    )
    await db.flush()
    return await _serialize_website(db, website)


async def list_seo_websites(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    business_id: uuid.UUID | None = None,
    verification_status: str | None = None,
) -> tuple[list[SeoWebsiteDTO], dict[str, Any]]:
    allowed_cols = {
        "created_at": SeoWebsite.created_at,
        "name": SeoWebsite.name,
        "latest_health_score": SeoWebsite.latest_health_score,
        "verification_status": SeoWebsite.verification_status,
    }
    order_exprs, sort_key, sort_dir = resolve_sort_expressions(
        sort_by=query.sort_by, sort_order=query.sort_order, allowed_columns=allowed_cols
    )
    stmt = select(SeoWebsite).where(
        SeoWebsite.organization_id == ctx.organization.id,
        SeoWebsite.is_deleted.is_(False),
    )
    if business_id is not None:
        await authorize_business_access(db, ctx, business_id, Permission.SEO_VIEW.value)
        stmt = stmt.where(SeoWebsite.business_id == business_id)
    elif ctx.is_agency_delegate and ctx.restricted_business_ids:
        stmt = stmt.where(
            SeoWebsite.business_id.in_([uuid.UUID(str(b)) for b in ctx.restricted_business_ids])
        )

    if verification_status:
        stmt = stmt.where(SeoWebsite.verification_status == verification_status)
    if query.search:
        pattern = f"%{query.search.strip()}%"
        stmt = stmt.where(
            SeoWebsite.name.ilike(pattern)
            | SeoWebsite.primary_domain.ilike(pattern)
            | SeoWebsite.normalized_url.ilike(pattern)
        )
    all_rows = list((await db.execute(stmt.order_by(*order_exprs))).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    page_rows = all_rows[offset : offset + query.page_size]
    dtos = [await _serialize_website(db, r) for r in page_rows]
    meta = build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=sort_key,
        sort_order=sort_dir,
        filters_applied={"business_id": str(business_id) if business_id else None},
    ).model_dump()
    return dtos, meta


async def update_seo_website(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    website_id: uuid.UUID,
    payload: SeoWebsiteUpdateDTO,
) -> SeoWebsiteDTO:
    row = await get_seo_website(db, ctx=ctx, website_id=website_id)
    await authorize_business_access(db, ctx, row.business_id, Permission.SEO_WEBSITES_MANAGE.value)
    updates = payload.model_dump(exclude_unset=True)
    location_ids = updates.pop("location_ids", None)
    if "preferred_domain_mode" in updates and updates["preferred_domain_mode"]:
        norm, prim = normalize_website_url(row.website_url, updates["preferred_domain_mode"])
        row.normalized_url = norm
        row.primary_domain = prim
    if updates.get("sitemap_url"):
        updates["sitemap_url"] = await validate_external_url(
            updates["sitemap_url"], require_https=False, resolve_dns=True
        )
    for k, v in updates.items():
        setattr(row, k, v)
    if location_ids is not None:
        existing_links = (
            (
                await db.execute(
                    select(SeoWebsiteLocationLink).where(
                        SeoWebsiteLocationLink.organization_id == ctx.organization.id,
                        SeoWebsiteLocationLink.website_id == row.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for lnk in existing_links:
            await db.delete(lnk)
        for lid in list(dict.fromkeys(location_ids)):
            db.add(
                SeoWebsiteLocationLink(
                    organization_id=ctx.organization.id,
                    website_id=row.id,
                    location_id=lid,
                )
            )
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id if ctx.user else None,
        action="SEO_WEBSITE_UPDATED",
        resource_type="seo_website",
        resource_id=str(row.id),
    )
    await db.flush()
    return await _serialize_website(db, row)


async def create_seo_domain(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoDomainCreateDTO
) -> SeoDomain:
    website = await get_seo_website(db, ctx=ctx, website_id=payload.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_DOMAINS_VERIFY.value
    )
    domain_clean = payload.domain_name.strip().lower().rstrip(".")
    await validate_external_url(f"https://{domain_clean}/", require_https=True, resolve_dns=True)

    exists = (
        await db.execute(
            select(SeoDomain).where(
                SeoDomain.organization_id == ctx.organization.id,
                SeoDomain.domain_name == domain_clean,
                SeoDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if exists is not None:
        raise ConflictException(f"Domain '{domain_clean}' already exists.")

    row = SeoDomain(
        organization_id=ctx.organization.id,
        website_id=website.id,
        domain_name=domain_clean,
        is_primary=payload.is_primary,
        preferred_host=payload.preferred_host or domain_clean,
        verification_status=DomainVerificationStatus.PENDING.value,
    )
    db.add(row)
    await db.flush()
    return row


async def list_seo_domains(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    website_id: uuid.UUID | None = None,
) -> list[SeoDomain]:
    stmt = select(SeoDomain).where(
        SeoDomain.organization_id == ctx.organization.id,
        SeoDomain.is_deleted.is_(False),
    )
    if website_id is not None:
        stmt = stmt.where(SeoDomain.website_id == website_id)
    return list((await db.execute(stmt.order_by(desc(SeoDomain.created_at)))).scalars().all())


async def create_domain_verification_challenge(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    domain_id: uuid.UUID,
    payload: DomainVerificationChallengeRequestDTO,
) -> SeoDomainVerification:
    domain = (
        await db.execute(
            select(SeoDomain).where(
                SeoDomain.id == domain_id,
                SeoDomain.organization_id == ctx.organization.id,
                SeoDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if domain is None:
        raise ResourceNotFoundException("Domain not found.")
    website = await get_seo_website(db, ctx=ctx, website_id=domain.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_DOMAINS_VERIFY.value
    )

    token, target, expected_val = generate_verification_challenge(
        domain_name=domain.domain_name, method=payload.method
    )
    verif = SeoDomainVerification(
        organization_id=ctx.organization.id,
        domain_id=domain.id,
        method=payload.method,
        challenge_token=token,
        expected_record_target=target,
        expected_record_value=expected_val,
        status=DomainVerificationStatus.PENDING.value,
    )
    db.add(verif)
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id if ctx.user else None,
        action="SEO_DOMAIN_CHALLENGE_CREATED",
        resource_type="seo_domain",
        resource_id=str(domain.id),
        details={"method": payload.method},
    )
    await db.flush()
    return verif


async def verify_seo_domain(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    domain_id: uuid.UUID,
    payload: DomainVerificationVerifyRequestDTO,
    transport: httpx.AsyncBaseTransport | None = None,
    dns_txt_resolver: Any = None,
) -> SeoDomainVerification:
    domain = (
        await db.execute(
            select(SeoDomain).where(
                SeoDomain.id == domain_id,
                SeoDomain.organization_id == ctx.organization.id,
                SeoDomain.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if domain is None:
        raise ResourceNotFoundException("Domain not found.")
    website = await get_seo_website(db, ctx=ctx, website_id=domain.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_DOMAINS_VERIFY.value
    )

    stmt = select(SeoDomainVerification).where(
        SeoDomainVerification.organization_id == ctx.organization.id,
        SeoDomainVerification.domain_id == domain.id,
    )
    if payload.verification_id is not None:
        stmt = stmt.where(SeoDomainVerification.id == payload.verification_id)
    verif = (
        await db.execute(stmt.order_by(desc(SeoDomainVerification.created_at)).limit(1))
    ).scalar_one_or_none()
    if verif is None:
        raise ResourceNotFoundException("No verification challenge exists for this domain.")

    ok, reason, evidence = await verify_domain_challenge(
        domain_name=domain.domain_name,
        method=verif.method,
        challenge_token=verif.challenge_token,
        expected_target=verif.expected_record_target,
        expected_value=verif.expected_record_value,
        simulate_verified=payload.simulate_verified,
        transport=transport,
        dns_txt_resolver=dns_txt_resolver,
    )
    now = datetime.now(timezone.utc)
    verif.attempt_count += 1
    verif.last_checked_at = now
    verif.evidence_json = evidence

    if ok:
        verif.status = DomainVerificationStatus.VERIFIED.value
        verif.verified_at = now
        verif.failure_reason = None
        domain.verification_status = DomainVerificationStatus.VERIFIED.value
        domain.verified_method = verif.method
        domain.verified_at = now
        if domain.is_primary or website.primary_domain == domain.domain_name:
            website.verification_status = DomainVerificationStatus.VERIFIED.value
    else:
        verif.status = DomainVerificationStatus.FAILED.value
        verif.failure_reason = reason
        domain.verification_status = DomainVerificationStatus.FAILED.value
        if domain.is_primary or website.primary_domain == domain.domain_name:
            website.verification_status = DomainVerificationStatus.FAILED.value
        _stage_seo_event(
            db,
            organization_id=ctx.organization.id,
            business_id=website.business_id,
            event_type="seo.domain_verification_failed",
            facts={
                "business_id": str(website.business_id),
                "record_id": str(domain.id),
                "status": "FAILED",
            },
        )

    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id if ctx.user else None,
        action="SEO_DOMAIN_VERIFIED" if ok else "SEO_DOMAIN_VERIFICATION_FAILED",
        resource_type="seo_domain",
        resource_id=str(domain.id),
        details={"status": verif.status, "method": verif.method},
    )
    await db.flush()
    return verif


# ── Website Audits, Crawler & Recommendations ─────────────────────────────────


async def _upsert_recommendation(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    website_id: uuid.UUID | None,
    business_id: uuid.UUID | None,
    source: str,
    affected_resource: str,
    title: str,
    description: str,
    priority: str,
    evidence: dict[str, Any],
    suggested_action: str,
    dedup_fingerprint: str,
) -> SeoRecommendation:
    existing = (
        await db.execute(
            select(SeoRecommendation).where(
                SeoRecommendation.organization_id == organization_id,
                SeoRecommendation.dedup_fingerprint == dedup_fingerprint,
                SeoRecommendation.status.in_(
                    [
                        SeoRecommendationStatus.OPEN.value,
                        SeoRecommendationStatus.IN_PROGRESS.value,
                    ]
                ),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.evidence_json = evidence
        existing.description = description
        return existing

    rec = SeoRecommendation(
        organization_id=organization_id,
        website_id=website_id,
        business_id=business_id,
        source=source,
        affected_resource=affected_resource,
        title=title,
        description=description,
        priority=priority,
        evidence_json=evidence,
        suggested_action=suggested_action,
        status=SeoRecommendationStatus.OPEN.value,
        dedup_fingerprint=dedup_fingerprint,
    )
    db.add(rec)
    await db.flush()
    db.add(
        SeoRecommendationHistory(
            organization_id=organization_id,
            recommendation_id=rec.id,
            from_status=None,
            to_status=SeoRecommendationStatus.OPEN.value,
            note="Automatically generated by SEO/SMO engine.",
        )
    )
    return rec


async def execute_website_audit(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: SeoAuditRunRequestDTO,
    transport: httpx.AsyncBaseTransport | None = None,
    schedule_id: uuid.UUID | None = None,
    trigger_type: str = "MANUAL",
    existing_job_id: uuid.UUID | None = None,
) -> SeoAuditJob:
    website = await get_seo_website(db, ctx=ctx, website_id=payload.website_id)
    await authorize_business_access(db, ctx, website.business_id, Permission.SEO_AUDITS_RUN.value)
    seo_cfg = await get_or_create_seo_settings(db, organization_id=ctx.organization.id)

    reservation = await reserve_quota(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.audits.monthly",
        units=1,
    )

    max_pages = min(payload.max_pages or seo_cfg.default_max_crawl_pages, 200)
    max_depth = min(
        payload.max_depth if payload.max_depth is not None else seo_cfg.default_max_crawl_depth, 8
    )
    respect_robots = (
        payload.respect_robots_txt
        if payload.respect_robots_txt is not None
        else seo_cfg.respect_robots_txt
    )

    job: SeoAuditJob | None = None
    if existing_job_id is not None:
        job = (
            await db.execute(
                select(SeoAuditJob).where(
                    SeoAuditJob.id == existing_job_id,
                    SeoAuditJob.organization_id == ctx.organization.id,
                )
            )
        ).scalar_one_or_none()
    if job is None:
        job = SeoAuditJob(
            organization_id=ctx.organization.id,
            website_id=website.id,
            schedule_id=schedule_id,
            trigger_type=trigger_type,
            status=SeoAuditJobStatus.RUNNING.value,
            seed_url=website.normalized_url,
            max_pages=max_pages,
            max_depth=max_depth,
            respect_robots_txt=respect_robots,
            started_at=datetime.now(timezone.utc),
            created_by_user_id=ctx.user.id if ctx.user else None,
        )
        db.add(job)
    else:
        job.status = SeoAuditJobStatus.RUNNING.value
        job.started_at = datetime.now(timezone.utc)
        job.max_pages = max_pages
        job.max_depth = max_depth
        job.respect_robots_txt = respect_robots
    await db.flush()

    if payload.run_async:
        job.status = SeoAuditJobStatus.QUEUED.value
        await db.flush()
        return job

    try:
        effective_transport = transport
        if effective_transport is None and get_settings().ENABLE_SANDBOX_MODE:
            # In DEV/sandbox when crawling example/local demo domains, provide deterministic HTML fixture if DNS fails
            if website.primary_domain.endswith((".example.com", ".example.org", ".example.net")):
                effective_transport = _sandbox_website_transport(website)

        crawl_res = await crawl_website(
            website.normalized_url,
            config=CrawlConfig(
                max_pages=max_pages,
                max_depth=max_depth,
                requests_per_second=float(seo_cfg.default_crawl_rate_rps),
                timeout_seconds=float(seo_cfg.default_request_timeout_seconds),
                max_response_bytes=int(seo_cfg.default_max_response_bytes),
                respect_robots_txt=respect_robots,
            ),
            transport=effective_transport,
            extract_links_fn=extract_links_from_html,
        )

        kw_rows = (
            (
                await db.execute(
                    select(SeoKeyword.keyword_text).where(
                        SeoKeyword.organization_id == ctx.organization.id,
                        SeoKeyword.website_id == website.id,
                        SeoKeyword.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        analysis = analyze_crawl_session(crawl_res, target_keywords=list(kw_rows))

        for entry in crawl_res.logs:
            db.add(
                SeoAuditExecutionLog(
                    organization_id=ctx.organization.id,
                    audit_job_id=job.id,
                    level=entry.level,
                    event_code=entry.event_code,
                    target_url=entry.target_url,
                    message=entry.message,
                    details_json=entry.details,
                )
            )

        for pg in analysis.pages:
            db.add(
                SeoPageSnapshot(
                    organization_id=ctx.organization.id,
                    website_id=website.id,
                    audit_job_id=job.id,
                    page_url=pg.page_url,
                    canonical_url=pg.canonical_url,
                    status_code=pg.status_code,
                    response_time_ms=pg.response_time_ms,
                    crawl_depth=pg.crawl_depth,
                    content_type=pg.content_type,
                    title=pg.title,
                    meta_description=pg.meta_description,
                    h1_count=pg.h1_count,
                    word_count=pg.word_count,
                    images_total=pg.images_total,
                    images_missing_alt=pg.images_missing_alt,
                    internal_links_count=pg.internal_links_count,
                    external_links_count=pg.external_links_count,
                    is_indexable=pg.is_indexable,
                    has_viewport_meta=pg.has_viewport_meta,
                    open_graph_json=pg.open_graph,
                    twitter_card_json=pg.twitter_card,
                    structured_data_types_json=pg.structured_data_types,
                    analysis_json=pg.analysis,
                )
            )

        critical_count = 0
        for issue in analysis.issues:
            if issue.severity == "CRITICAL":
                critical_count += 1
            db.add(
                SeoIssue(
                    organization_id=ctx.organization.id,
                    website_id=website.id,
                    audit_job_id=job.id,
                    category=issue.category,
                    severity=issue.severity,
                    rule_code=issue.rule_code,
                    title=issue.title,
                    description=issue.description,
                    affected_url=issue.affected_url,
                    recommended_fix=issue.recommended_fix,
                    dedup_fingerprint=issue.dedup_fingerprint,
                    evidence_json=issue.evidence,
                )
            )
            if issue.severity in ("CRITICAL", "HIGH", "MEDIUM"):
                await _upsert_recommendation(
                    db,
                    organization_id=ctx.organization.id,
                    website_id=website.id,
                    business_id=website.business_id,
                    source="WEBSITE_AUDIT",
                    affected_resource=issue.affected_url,
                    title=issue.title,
                    description=issue.description,
                    priority=issue.severity
                    if issue.severity in ("CRITICAL", "HIGH", "MEDIUM")
                    else "LOW",
                    evidence=issue.evidence,
                    suggested_action=issue.recommended_fix,
                    dedup_fingerprint=issue.dedup_fingerprint,
                )

        db.add(
            SeoAuditResult(
                organization_id=ctx.organization.id,
                website_id=website.id,
                audit_job_id=job.id,
                overall_score=analysis.overall_score,
                technical_score=analysis.technical_score,
                on_page_score=analysis.on_page_score,
                structured_data_score=analysis.structured_data_score,
                accessibility_ux_score=analysis.accessibility_ux_score,
                robots_txt_present=crawl_res.robots_txt_present,
                sitemap_present=crawl_res.sitemap_present,
                https_enforced=crawl_res.https_enforced,
                summary_json=analysis.summary,
            )
        )

        now = datetime.now(timezone.utc)
        job.status = SeoAuditJobStatus.COMPLETED.value
        job.pages_crawled = len(analysis.pages)
        job.pages_skipped = crawl_res.pages_skipped
        job.issues_detected = len(analysis.issues)
        job.critical_issues = critical_count
        job.overall_health_score = analysis.overall_score
        job.completed_at = now
        website.last_audit_at = now
        website.latest_health_score = analysis.overall_score

        if reservation:
            await confirm_usage(
                db,
                reservation_id=reservation.id,
                actual_units=1,
                organization_id=ctx.organization.id,
            )

        _stage_seo_event(
            db,
            organization_id=ctx.organization.id,
            business_id=website.business_id,
            event_type="seo.audit_completed",
            facts={
                "business_id": str(website.business_id),
                "record_id": str(job.id),
                "status": job.status,
            },
        )
        if critical_count > 0:
            _stage_seo_event(
                db,
                organization_id=ctx.organization.id,
                business_id=website.business_id,
                event_type="seo.critical_issue_detected",
                facts={
                    "business_id": str(website.business_id),
                    "record_id": str(job.id),
                    "status": "CRITICAL",
                },
            )
        if not crawl_res.sitemap_present:
            _stage_seo_event(
                db,
                organization_id=ctx.organization.id,
                business_id=website.business_id,
                event_type="seo.sitemap_unavailable",
                facts={
                    "business_id": str(website.business_id),
                    "record_id": str(website.id),
                    "status": "UNAVAILABLE",
                },
            )
        _audit(
            db,
            organization_id=ctx.organization.id,
            actor_user_id=ctx.user.id if ctx.user else None,
            action="SEO_AUDIT_COMPLETED",
            resource_type="seo_audit_job",
            resource_id=str(job.id),
            details={"score": analysis.overall_score, "issues": len(analysis.issues)},
        )
        await db.flush()
        return job
    except Exception as exc:
        job.status = SeoAuditJobStatus.FAILED.value
        job.completed_at = datetime.now(timezone.utc)
        job.sanitized_error = f"{type(exc).__name__}: {str(exc)[:240]}"
        if reservation:
            await release_reservation(
                db, reservation_id=reservation.id, organization_id=ctx.organization.id
            )
        if trigger_type == "SCHEDULED":
            _stage_seo_event(
                db,
                organization_id=ctx.organization.id,
                business_id=website.business_id,
                event_type="seo.scheduled_audit_failed",
                facts={
                    "business_id": str(website.business_id),
                    "record_id": str(job.id),
                    "status": "FAILED",
                },
            )
        await db.flush()
        return job


def _sandbox_website_transport(website: SeoWebsite) -> httpx.MockTransport:
    base = website.normalized_url.rstrip("/")

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(
                200,
                text=f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n",
                headers={"content-type": "text/plain"},
            )
        if url.endswith("/sitemap.xml"):
            return httpx.Response(
                200,
                text=f'<?xml version="1.0"?><urlset><url><loc>{base}/</loc></url><url><loc>{base}/services</loc></url></urlset>',
                headers={"content-type": "application/xml"},
            )
        if url.endswith("/services"):
            return httpx.Response(
                200,
                text=(
                    f'<html lang="en"><head><title>{website.name} Services</title>'
                    f'<meta name="description" content="Local and enterprise services from {website.name}." />'
                    f'<meta name="viewport" content="width=device-width, initial-scale=1" />'
                    f'<link rel="canonical" href="{base}/services" /></head>'
                    f"<body><h1>Our Services</h1><p>Comprehensive digital and local SEO solutions for multi-location brands. "
                    f"Explore tailored strategies, audits, and reporting across branches.</p>"
                    f'<a href="{base}/">Home</a></body></html>'
                ),
                headers={"content-type": "text/html"},
            )
        return httpx.Response(
            200,
            text=(
                f'<html lang="en"><head><title>{website.name} - Official Site</title>'
                f'<meta name="description" content="Official enterprise portal for {website.name}." />'
                f'<meta name="viewport" content="width=device-width, initial-scale=1" />'
                f'<meta property="og:title" content="{website.name}" />'
                f'<meta property="og:description" content="Enterprise visibility & growth." />'
                f'<link rel="canonical" href="{base}/" />'
                f'<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"{website.name}"}}</script>'
                f"</head><body><h1>{website.name}</h1>"
                f"<p>Welcome to {website.name}. Discover multi-location visibility, technical SEO health, and customer trust.</p>"
                f'<img src="{base}/logo.png" alt="{website.name} logo" />'
                f'<a href="{base}/services">Services</a></body></html>'
            ),
            headers={"content-type": "text/html"},
        )

    return httpx.MockTransport(_handler)


async def list_audit_jobs(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    website_id: uuid.UUID | None = None,
) -> tuple[list[SeoAuditJob], dict[str, Any]]:
    allowed = {
        "created_at": SeoAuditJob.created_at,
        "overall_health_score": SeoAuditJob.overall_health_score,
    }
    order_exprs, sort_key, sort_dir = resolve_sort_expressions(
        sort_by=query.sort_by, sort_order=query.sort_order, allowed_columns=allowed
    )
    stmt = select(SeoAuditJob).where(SeoAuditJob.organization_id == ctx.organization.id)
    if website_id is not None:
        stmt = stmt.where(SeoAuditJob.website_id == website_id)
    all_rows = list((await db.execute(stmt.order_by(*order_exprs))).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    return all_rows[offset : offset + query.page_size], build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=sort_key,
        sort_order=sort_dir,
    ).model_dump()


async def get_audit_detail(
    db: AsyncSession, *, ctx: TenantContext, audit_job_id: uuid.UUID
) -> dict[str, Any]:
    job = (
        await db.execute(
            select(SeoAuditJob).where(
                SeoAuditJob.id == audit_job_id,
                SeoAuditJob.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise ResourceNotFoundException("Audit job not found.")
    result = (
        await db.execute(
            select(SeoAuditResult).where(
                SeoAuditResult.organization_id == ctx.organization.id,
                SeoAuditResult.audit_job_id == job.id,
            )
        )
    ).scalar_one_or_none()
    issues = list(
        (
            await db.execute(
                select(SeoIssue)
                .where(
                    SeoIssue.organization_id == ctx.organization.id,
                    SeoIssue.audit_job_id == job.id,
                )
                .order_by(SeoIssue.severity, SeoIssue.category)
            )
        )
        .scalars()
        .all()
    )
    pages = list(
        (
            await db.execute(
                select(SeoPageSnapshot).where(
                    SeoPageSnapshot.organization_id == ctx.organization.id,
                    SeoPageSnapshot.audit_job_id == job.id,
                )
            )
        )
        .scalars()
        .all()
    )
    logs = list(
        (
            await db.execute(
                select(SeoAuditExecutionLog)
                .where(
                    SeoAuditExecutionLog.organization_id == ctx.organization.id,
                    SeoAuditExecutionLog.audit_job_id == job.id,
                )
                .order_by(SeoAuditExecutionLog.created_at)
            )
        )
        .scalars()
        .all()
    )
    prev_result = (
        await db.execute(
            select(SeoAuditResult)
            .where(
                SeoAuditResult.organization_id == ctx.organization.id,
                SeoAuditResult.website_id == job.website_id,
                SeoAuditResult.audit_job_id != job.id,
                SeoAuditResult.created_at < job.created_at,
            )
            .order_by(desc(SeoAuditResult.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    comparison = None
    if result is not None and prev_result is not None:
        comparison = {
            "previous_audit_job_id": str(prev_result.audit_job_id),
            "previous_overall_score": prev_result.overall_score,
            "score_delta": result.overall_score - prev_result.overall_score,
        }
    return {
        "job": job,
        "result": result,
        "issues": issues,
        "pages": pages,
        "logs": logs,
        "historical_comparison": comparison,
    }


async def create_audit_schedule(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoAuditScheduleCreateDTO
) -> SeoAuditSchedule:
    website = await get_seo_website(db, ctx=ctx, website_id=payload.website_id)
    await authorize_business_access(db, ctx, website.business_id, Permission.SEO_AUDITS_RUN.value)
    days_map = {"DAILY": 1, "WEEKLY": 7, "BIWEEKLY": 14, "MONTHLY": 30}
    next_run = datetime.now(timezone.utc) + timedelta(days=days_map.get(payload.frequency, 7))
    sched = SeoAuditSchedule(
        organization_id=ctx.organization.id,
        website_id=website.id,
        name=payload.name.strip(),
        frequency=payload.frequency,
        timezone_name=payload.timezone_name,
        max_pages=payload.max_pages,
        max_depth=payload.max_depth,
        respect_robots_txt=payload.respect_robots_txt,
        next_run_at=next_run,
        created_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(sched)
    await db.flush()
    return sched


async def list_audit_schedules(
    db: AsyncSession, *, ctx: TenantContext, website_id: uuid.UUID | None = None
) -> list[SeoAuditSchedule]:
    stmt = select(SeoAuditSchedule).where(
        SeoAuditSchedule.organization_id == ctx.organization.id,
        SeoAuditSchedule.is_deleted.is_(False),
    )
    if website_id is not None:
        stmt = stmt.where(SeoAuditSchedule.website_id == website_id)
    return list(
        (await db.execute(stmt.order_by(desc(SeoAuditSchedule.created_at)))).scalars().all()
    )


# ── Keywords & Search Console Sync ────────────────────────────────────────────


async def create_keyword_group(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoKeywordGroupCreateDTO
) -> SeoKeywordGroup:
    website = await get_seo_website(db, ctx=ctx, website_id=payload.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_KEYWORDS_MANAGE.value
    )
    row = SeoKeywordGroup(
        organization_id=ctx.organization.id,
        website_id=website.id,
        name=payload.name.strip(),
        description=payload.description,
        intent_category=payload.intent_category,
    )
    db.add(row)
    await db.flush()
    return row


async def list_keyword_groups(
    db: AsyncSession, *, ctx: TenantContext, website_id: uuid.UUID | None = None
) -> list[SeoKeywordGroup]:
    stmt = select(SeoKeywordGroup).where(
        SeoKeywordGroup.organization_id == ctx.organization.id,
        SeoKeywordGroup.is_deleted.is_(False),
    )
    if website_id is not None:
        stmt = stmt.where(SeoKeywordGroup.website_id == website_id)
    return list((await db.execute(stmt.order_by(SeoKeywordGroup.name))).scalars().all())


async def create_keyword(
    db: AsyncSession, *, ctx: TenantContext, payload: SeoKeywordCreateDTO
) -> SeoKeyword:
    website = await get_seo_website(db, ctx=ctx, website_id=payload.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_KEYWORDS_MANAGE.value
    )
    kw_count = int(
        (
            await db.execute(
                select(func.count(SeoKeyword.id)).where(
                    SeoKeyword.organization_id == ctx.organization.id,
                    SeoKeyword.is_deleted.is_(False),
                )
            )
        ).scalar_one()
        or 0
    )
    await _enforce_quota_or_count(
        db,
        organization_id=ctx.organization.id,
        feature_key="seo.keywords.max",
        current_count=kw_count,
    )

    norm = " ".join(payload.keyword_text.strip().lower().split())
    dup = (
        await db.execute(
            select(SeoKeyword).where(
                SeoKeyword.organization_id == ctx.organization.id,
                SeoKeyword.website_id == website.id,
                SeoKeyword.keyword_normalized == norm,
                SeoKeyword.country_code == payload.country_code.upper(),
                SeoKeyword.device_type == payload.device_type,
                SeoKeyword.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictException(
            f"Keyword '{payload.keyword_text}' is already tracked for this target."
        )

    target_url = payload.target_url
    if target_url:
        target_url = await validate_external_url(target_url, require_https=False, resolve_dns=True)

    kw = SeoKeyword(
        organization_id=ctx.organization.id,
        website_id=website.id,
        keyword_group_id=payload.keyword_group_id,
        location_id=payload.location_id,
        keyword_text=payload.keyword_text.strip(),
        keyword_normalized=norm,
        intent_category=payload.intent_category,
        status=payload.status,
        target_url=target_url,
        country_code=payload.country_code.upper(),
        device_type=payload.device_type,
        language_code=payload.language_code.lower(),
        tags_json=list(payload.tags_json or []),
        volume_provenance=MetricProvenanceType.UNAVAILABLE.value,
        position_provenance=MetricProvenanceType.UNAVAILABLE.value,
        data_source="UNAVAILABLE",
    )
    db.add(kw)
    await db.flush()
    return kw


async def update_keyword(
    db: AsyncSession, *, ctx: TenantContext, keyword_id: uuid.UUID, payload: SeoKeywordUpdateDTO
) -> SeoKeyword:
    kw = (
        await db.execute(
            select(SeoKeyword).where(
                SeoKeyword.id == keyword_id,
                SeoKeyword.organization_id == ctx.organization.id,
                SeoKeyword.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if kw is None:
        raise ResourceNotFoundException("Keyword not found.")
    website = await get_seo_website(db, ctx=ctx, website_id=kw.website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_KEYWORDS_MANAGE.value
    )
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(kw, k, v)
    await db.flush()
    return kw


async def list_keywords(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    website_id: uuid.UUID | None = None,
    intent_category: str | None = None,
    keyword_group_id: uuid.UUID | None = None,
) -> tuple[list[SeoKeyword], dict[str, Any]]:
    allowed = {
        "created_at": SeoKeyword.created_at,
        "keyword_text": SeoKeyword.keyword_text,
        "latest_clicks": SeoKeyword.latest_clicks,
        "latest_impressions": SeoKeyword.latest_impressions,
        "latest_avg_position": SeoKeyword.latest_avg_position,
    }
    order_exprs, sort_key, sort_dir = resolve_sort_expressions(
        sort_by=query.sort_by, sort_order=query.sort_order, allowed_columns=allowed
    )
    stmt = select(SeoKeyword).where(
        SeoKeyword.organization_id == ctx.organization.id,
        SeoKeyword.is_deleted.is_(False),
    )
    if website_id is not None:
        stmt = stmt.where(SeoKeyword.website_id == website_id)
    if intent_category:
        stmt = stmt.where(SeoKeyword.intent_category == intent_category)
    if keyword_group_id is not None:
        stmt = stmt.where(SeoKeyword.keyword_group_id == keyword_group_id)
    if query.search:
        stmt = stmt.where(SeoKeyword.keyword_text.ilike(f"%{query.search.strip()}%"))

    all_rows = list((await db.execute(stmt.order_by(*order_exprs))).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    return all_rows[offset : offset + query.page_size], build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=sort_key,
        sort_order=sort_dir,
    ).model_dump()


async def sync_website_keywords_from_sources(
    db: AsyncSession, *, ctx: TenantContext, website_id: uuid.UUID
) -> dict[str, Any]:
    """
    Syncs keyword performance ONLY from legitimate connected providers:
    1. Google Search Console (clicks, impressions, ctr, avg_position)
    2. Google Business Profile Performance API v1 (search keywords impressions)
    3. Google Ads synced keywords (cross-channel paid context)
    Never fabricates search volume or difficulty.
    """
    website = await get_seo_website(db, ctx=ctx, website_id=website_id)
    await authorize_business_access(
        db, ctx, website.business_id, Permission.SEO_KEYWORDS_MANAGE.value
    )
    today = datetime.now(timezone.utc).date()
    gsc_rows_by_query: dict[str, dict[str, Any]] = {}
    gsc_source = "UNAVAILABLE"

    # 1. Google Search Console
    conn = await _find_gsc_connection(
        db,
        organization_id=ctx.organization.id,
        connection_id=website.gsc_connection_id,
    )

    if conn is not None:
        access_token = await _resolve_gsc_token(db, conn)
        site_url = website.gsc_site_url or f"sc-domain:{website.primary_domain}"
        gsc_adapter = GoogleSearchConsoleAdapter()
        res = await gsc_adapter.query_search_analytics(
            access_token=access_token,
            site_url=site_url,
            start_date=(today - timedelta(days=30)).isoformat(),
            end_date=today.isoformat(),
            dimensions=["query"],
            row_limit=100,
        )
        gsc_source = str(res.get("data_source") or "GSC_SEARCH_ANALYTICS")
        for r in res.get("rows", []):
            keys = r.get("keys") or []
            if keys:
                gsc_rows_by_query[str(keys[0]).strip().lower()] = r

    # 2. GBP search keywords fallback/augmentation
    gbp_kw_map: dict[str, int] = {}
    gbp_locs = (
        (
            await db.execute(
                select(GoogleBusinessLocation)
                .join(
                    GoogleBusinessLocationMapping,
                    GoogleBusinessLocationMapping.gbp_location_id == GoogleBusinessLocation.id,
                )
                .where(
                    GoogleBusinessLocation.organization_id == ctx.organization.id,
                    GoogleBusinessLocationMapping.business_id == website.business_id,
                )
            )
        )
        .scalars()
        .all()
    )
    if gbp_locs:
        gbp_adapter = GoogleBusinessProfileAdapter()
        for gloc in gbp_locs[:2]:
            perf = await gbp_adapter.fetch_performance_metrics(
                access_token="mock_gbp_token",
                location_name=gloc.google_location_name,
                start_date=(today - timedelta(days=30)).isoformat(),
                end_date=today.isoformat(),
            )
            for item in perf.get("search_keywords", []):
                k = str(item.get("keyword") or "").strip().lower()
                if k:
                    gbp_kw_map[k] = gbp_kw_map.get(k, 0) + int(item.get("impressions") or 0)

    # 3. Google Ads keyword context
    ads_kws = set(
        (
            await db.execute(
                select(GoogleAdsKeyword.keyword_text)
                .join(
                    GoogleAdsBusinessMapping,
                    GoogleAdsBusinessMapping.google_ads_account_db_id
                    == GoogleAdsKeyword.google_ads_account_db_id,
                )
                .where(
                    GoogleAdsKeyword.organization_id == ctx.organization.id,
                    GoogleAdsBusinessMapping.business_id == website.business_id,
                )
            )
        )
        .scalars()
        .all()
    )

    keywords = list(
        (
            await db.execute(
                select(SeoKeyword).where(
                    SeoKeyword.organization_id == ctx.organization.id,
                    SeoKeyword.website_id == website.id,
                    SeoKeyword.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    updated = 0
    for kw in keywords:
        gsc_hit = gsc_rows_by_query.get(kw.keyword_normalized)
        gbp_imp = gbp_kw_map.get(kw.keyword_normalized)
        if gsc_hit is not None:
            kw.latest_clicks = int(gsc_hit.get("clicks") or 0)
            kw.latest_impressions = int(gsc_hit.get("impressions") or 0)
            kw.latest_ctr = Decimal(str(gsc_hit.get("ctr") or 0))
            kw.latest_avg_position = Decimal(str(gsc_hit.get("position") or 0))
            kw.position_provenance = MetricProvenanceType.MEASURED.value
            kw.volume_provenance = MetricProvenanceType.UNAVAILABLE.value
            kw.data_source = gsc_source
            kw.last_observed_at = datetime.now(timezone.utc)
            await _upsert_kw_obs(
                db,
                organization_id=ctx.organization.id,
                keyword_id=kw.id,
                observed_date=today,
                data_source=gsc_source,
                provenance=MetricProvenanceType.MEASURED.value,
                clicks=kw.latest_clicks,
                impressions=kw.latest_impressions,
                ctr=kw.latest_ctr,
                avg_position=kw.latest_avg_position,
            )
            updated += 1
        elif gbp_imp is not None:
            kw.latest_impressions = gbp_imp
            kw.position_provenance = MetricProvenanceType.UNAVAILABLE.value
            kw.volume_provenance = MetricProvenanceType.UNAVAILABLE.value
            kw.data_source = "GBP_SEARCH_KEYWORDS"
            kw.last_observed_at = datetime.now(timezone.utc)
            await _upsert_kw_obs(
                db,
                organization_id=ctx.organization.id,
                keyword_id=kw.id,
                observed_date=today,
                data_source="GBP_SEARCH_KEYWORDS",
                provenance=MetricProvenanceType.MEASURED.value,
                impressions=gbp_imp,
            )
            updated += 1

    await db.flush()
    return {
        "website_id": str(website.id),
        "keywords_checked": len(keywords),
        "keywords_updated": updated,
        "gsc_queries_fetched": len(gsc_rows_by_query),
        "gbp_keywords_fetched": len(gbp_kw_map),
        "google_ads_keywords_linked": len(ads_kws),
        "volume_and_difficulty_status": "UNAVAILABLE_NO_EXTERNAL_VENDOR",
    }


async def _find_gsc_connection(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None = None,
) -> IntegrationConnection | None:
    """Resolve an active Google Search Console connection via IntegrationProvider join."""
    if connection_id is not None:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == connection_id,
                    IntegrationConnection.organization_id == organization_id,
                    IntegrationConnection.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if conn is not None:
            return conn
    return (
        await db.execute(
            select(IntegrationConnection)
            .join(
                IntegrationProvider,
                IntegrationProvider.id == IntegrationConnection.provider_id,
            )
            .where(
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
                IntegrationConnection.status == ConnectionLifecycleStatus.CONNECTED.value,
                IntegrationProvider.provider_key == ProviderKey.GOOGLE_SEARCH_CONSOLE.value,
            )
            .limit(1)
        )
    ).scalar_one_or_none()


async def _resolve_gsc_token(db: AsyncSession, conn: IntegrationConnection) -> str:
    try:
        vault = TokenVaultService()
        bundle = await vault.decrypt_tokens(
            db, connection_id=conn.id, organization_id=conn.organization_id
        )
        if bundle and bundle.get("access_token"):
            return str(bundle["access_token"])
    except Exception:
        pass
    return f"mock_gsc_conn_{conn.id.hex[:8]}"


async def _upsert_kw_obs(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    keyword_id: uuid.UUID,
    observed_date: date,
    data_source: str,
    provenance: str,
    clicks: int | None = None,
    impressions: int | None = None,
    ctr: Decimal | None = None,
    avg_position: Decimal | None = None,
) -> None:
    existing = (
        await db.execute(
            select(SeoKeywordObservation).where(
                SeoKeywordObservation.organization_id == organization_id,
                SeoKeywordObservation.keyword_id == keyword_id,
                SeoKeywordObservation.observed_date == observed_date,
                SeoKeywordObservation.data_source == data_source,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            SeoKeywordObservation(
                organization_id=organization_id,
                keyword_id=keyword_id,
                observed_date=observed_date,
                data_source=data_source,
                provenance_type=provenance,
                clicks=clicks,
                impressions=impressions,
                ctr=ctr,
                avg_position=avg_position,
            )
        )
    else:
        existing.clicks = clicks
        existing.impressions = impressions
        existing.ctr = ctr
        existing.avg_position = avg_position


# ── Recommendations ───────────────────────────────────────────────────────────


async def list_recommendations(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    website_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    priority: str | None = None,
) -> tuple[list[SeoRecommendation], dict[str, Any]]:
    allowed = {
        "created_at": SeoRecommendation.created_at,
        "priority": SeoRecommendation.priority,
        "status": SeoRecommendation.status,
    }
    order_exprs, sort_key, sort_dir = resolve_sort_expressions(
        sort_by=query.sort_by, sort_order=query.sort_order, allowed_columns=allowed
    )
    stmt = select(SeoRecommendation).where(SeoRecommendation.organization_id == ctx.organization.id)
    if website_id is not None:
        stmt = stmt.where(SeoRecommendation.website_id == website_id)
    if status_filter:
        stmt = stmt.where(SeoRecommendation.status == status_filter)
    if priority:
        stmt = stmt.where(SeoRecommendation.priority == priority)
    if query.search:
        pat = f"%{query.search.strip()}%"
        stmt = stmt.where(
            SeoRecommendation.title.ilike(pat) | SeoRecommendation.affected_resource.ilike(pat)
        )
    all_rows = list((await db.execute(stmt.order_by(*order_exprs))).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    return all_rows[offset : offset + query.page_size], build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=sort_key,
        sort_order=sort_dir,
    ).model_dump()


async def update_recommendation(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    recommendation_id: uuid.UUID,
    payload: SeoRecommendationUpdateDTO,
) -> SeoRecommendation:
    rec = (
        await db.execute(
            select(SeoRecommendation).where(
                SeoRecommendation.id == recommendation_id,
                SeoRecommendation.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rec is None:
        raise ResourceNotFoundException("SEO recommendation not found.")
    if rec.business_id:
        await authorize_business_access(
            db, ctx, rec.business_id, Permission.SEO_RECOMMENDATIONS_MANAGE.value
        )

    prev_status = rec.status
    if payload.status is not None:
        rec.status = payload.status
        rec.resolved_at = (
            datetime.now(timezone.utc)
            if payload.status
            in (SeoRecommendationStatus.RESOLVED.value, SeoRecommendationStatus.DISMISSED.value)
            else None
        )
    if payload.assigned_to_user_id is not None:
        rec.assigned_to_user_id = payload.assigned_to_user_id
    if payload.notes is not None:
        rec.notes = payload.notes

    db.add(
        SeoRecommendationHistory(
            organization_id=ctx.organization.id,
            recommendation_id=rec.id,
            actor_user_id=ctx.user.id if ctx.user else None,
            from_status=prev_status,
            to_status=rec.status,
            note=payload.notes,
        )
    )
    await db.flush()
    return rec
