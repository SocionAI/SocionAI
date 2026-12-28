"""
Brand-Aware Context Assembler for AI Content Generation.
Reuses Business, BusinessLocation, BusinessProductService, BusinessBrandProfile, and
BusinessBrandAsset via public business service methods, keeping Customer brand identity strictly
separate from SocionAI platform branding.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission
from app.core.tenancy import TenantContext
from app.modules.ai_engine.models import AiBrandVoicePreset, AiBrandVoiceProfile
from app.modules.business import services as biz_services


@dataclass(slots=True)
class AssembledBrandContext:
    """Structured customer brand context passed safely to AI prompts (never SocionAI branding)."""

    business_id: uuid.UUID
    organization_id: uuid.UUID
    business_name: str
    description: str
    category_or_type: str
    preferred_language: str
    target_audience: str
    voice_preset: str
    brand_voice_description: str
    communication_style: str
    brand_guidelines: str
    brand_colors: list[str]
    approved_terminology: list[str] = field(default_factory=list)
    restricted_terminology: list[str] = field(default_factory=list)
    preferred_ctas: list[str] = field(default_factory=list)
    approved_claims: list[str] = field(default_factory=list)
    products_and_services: list[dict[str, Any]] = field(default_factory=list)
    branch_info: dict[str, Any] | None = None
    brand_assets: list[dict[str, Any]] = field(default_factory=list)
    brand_voice_profile_id: uuid.UUID | None = None

    def to_prompt_block(self) -> str:
        """Formats verified customer brand data with strict factual integrity instructions."""
        lines = [
            f"Customer Business Name: {self.business_name}",
            f"Category / Type: {self.category_or_type}",
            f"Business Description: {self.description}",
            f"Preferred Language: {self.preferred_language}",
            f"Target Audience: {self.target_audience}",
            f"Brand Voice Preset: {self.voice_preset}",
            f"Communication Style: {self.communication_style}",
            f"Brand Voice Notes: {self.brand_voice_description}",
        ]
        if self.brand_guidelines:
            lines.append(f"Brand Guidelines: {self.brand_guidelines}")
        if self.brand_colors:
            lines.append(f"Customer Brand Colors: {', '.join(self.brand_colors)}")
        if self.approved_terminology:
            lines.append(f"Approved Terminology: {', '.join(self.approved_terminology)}")
        if self.restricted_terminology:
            lines.append(
                f"RESTRICTED / FORBIDDEN TERMS (DO NOT USE): {', '.join(self.restricted_terminology)}"
            )
        if self.preferred_ctas:
            lines.append(f"Preferred CTAs: {', '.join(self.preferred_ctas)}")
        if self.approved_claims:
            lines.append(f"Approved Factual Claims: {', '.join(self.approved_claims)}")
        if self.branch_info:
            lines.append(
                f"Branch / Location Context: {self.branch_info.get('name')} "
                f"({self.branch_info.get('city')}, {self.branch_info.get('country')})"
            )
        if self.products_and_services:
            prods = "; ".join(
                f"{p['name']}"
                + (f" ({p['price']} {p['currency']})" if p.get("price") is not None else "")
                for p in self.products_and_services[:8]
            )
            lines.append(f"Verified Products/Services: {prods}")
        lines.append(
            "FACTUAL POLICY: Never confuse platform SocionAI branding with this customer's business. "
            "Never invent prices, discounts, awards, or certifications not present above."
        )
        return "\n".join(lines)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "business_id": str(self.business_id),
            "business_name": self.business_name,
            "description": self.description,
            "category_or_type": self.category_or_type,
            "preferred_language": self.preferred_language,
            "target_audience": self.target_audience,
            "voice_preset": self.voice_preset,
            "brand_voice_description": self.brand_voice_description,
            "communication_style": self.communication_style,
            "brand_guidelines": self.brand_guidelines,
            "brand_colors": self.brand_colors,
            "approved_terminology": self.approved_terminology,
            "restricted_terminology": self.restricted_terminology,
            "preferred_ctas": self.preferred_ctas,
            "approved_claims": self.approved_claims,
            "products_and_services": self.products_and_services,
            "branch_info": self.branch_info,
            "brand_assets": self.brand_assets,
            "brand_voice_profile_id": (
                str(self.brand_voice_profile_id) if self.brand_voice_profile_id else None
            ),
        }


async def assemble_brand_context(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    brand_voice_profile_id: uuid.UUID | None = None,
    tone_override: str | None = None,
    language_override: str | None = None,
    target_audience_override: str | None = None,
    brand_context_override: dict[str, Any] | None = None,
) -> AssembledBrandContext:
    """Assembles tenant-isolated brand context from Business, BrandProfile, Branches, and AI Voices."""
    org_id = tenant_context.organization.id
    await biz_services.authorize_business_access(
        db,
        tenant_context,
        business_id=business_id,
        permission=Permission.AI_VIEW.value,
        location_id=location_id,
    )

    biz = await biz_services.get_business(db, business_id, organization_id=org_id)
    profile = await biz_services.get_brand_profile(db, business_id, organization_id=org_id)
    assets = await biz_services.list_brand_assets(db, business_id, organization_id=org_id)

    branch_data: dict[str, Any] | None = None
    products_list: list[dict[str, Any]] = []
    if location_id is not None:
        loc = await biz_services.get_location(
            db, location_id=location_id, business_id=business_id, organization_id=org_id
        )
        branch_data = {
            "id": str(loc.id),
            "name": loc.name,
            "city": loc.city,
            "state": loc.state,
            "country": loc.country,
            "phone": loc.phone,
            "website": loc.website,
            "timezone": loc.timezone,
        }
        resolved_prods = await biz_services.list_branch_products(
            db, business_id=business_id, location_id=location_id, organization_id=org_id
        )
        for rp in resolved_prods:
            if rp.is_available_at_branch:
                products_list.append(
                    {
                        "id": str(rp.product_id),
                        "name": rp.name,
                        "item_type": str(rp.item_type),
                        "description": rp.description,
                        "price": str(rp.effective_price)
                        if rp.effective_price is not None
                        else None,
                        "currency": rp.currency,
                    }
                )
    else:
        prods, _total = await biz_services.list_products(
            db, business_id=business_id, organization_id=org_id
        )
        for p in prods:
            if p.is_active:
                products_list.append(
                    {
                        "id": str(p.id),
                        "name": p.name,
                        "item_type": str(p.item_type),
                        "description": p.description,
                        "price": str(p.price) if p.price is not None else None,
                        "currency": p.currency,
                    }
                )

    voice: AiBrandVoiceProfile | None = None
    if brand_voice_profile_id is not None:
        voice = (
            await db.execute(
                select(AiBrandVoiceProfile).where(
                    AiBrandVoiceProfile.id == brand_voice_profile_id,
                    AiBrandVoiceProfile.organization_id == org_id,
                    AiBrandVoiceProfile.business_id == business_id,
                    AiBrandVoiceProfile.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
    if voice is None:
        voice = (
            await db.execute(
                select(AiBrandVoiceProfile)
                .where(
                    AiBrandVoiceProfile.organization_id == org_id,
                    AiBrandVoiceProfile.business_id == business_id,
                    AiBrandVoiceProfile.is_deleted.is_(False),
                )
                .order_by(
                    AiBrandVoiceProfile.is_default.desc(), AiBrandVoiceProfile.created_at.desc()
                )
                .limit(1)
            )
        ).scalar_one_or_none()

    colors = [
        c for c in (profile.primary_color, profile.secondary_color, profile.accent_color) if c
    ]
    ai_prefs = dict(profile.ai_generation_preferences or {})
    ov = brand_context_override or {}

    ctx = AssembledBrandContext(
        business_id=biz.id,
        organization_id=org_id,
        business_name=str(ov.get("business_name") or biz.brand_name or biz.name),
        description=str(
            ov.get("description")
            or biz.long_description
            or biz.short_description
            or f"Commercial offerings provided by {biz.name}."
        ),
        category_or_type=str(ov.get("category") or biz.business_type or "Business Services"),
        preferred_language=str(
            language_override
            or ov.get("preferred_language")
            or (voice.preferred_language if voice else None)
            or biz.content_language
            or "en"
        ),
        target_audience=str(
            target_audience_override
            or ov.get("target_audience")
            or (voice.target_audience if voice else None)
            or biz.target_audience
            or "Prospective and returning local/digital customers"
        ),
        voice_preset=str(
            tone_override
            or ov.get("voice_preset")
            or (voice.voice_preset if voice else None)
            or AiBrandVoicePreset.PROFESSIONAL.value
        ),
        brand_voice_description=str(
            ov.get("brand_voice_description")
            or profile.brand_voice_description
            or biz.brand_voice
            or "Clear, trustworthy, and helpful"
        ),
        communication_style=str(
            ov.get("communication_style")
            or (voice.communication_style if voice else None)
            or profile.visual_style
            or "Direct, informative, audience-centric"
        ),
        brand_guidelines=str(
            ov.get("brand_guidelines")
            or (voice.brand_guidelines_override if voice else None)
            or profile.content_guidelines
            or ""
        ),
        brand_colors=list(ov.get("brand_colors") or colors),
        approved_terminology=list(
            ov.get("approved_terminology")
            or (voice.approved_terminology_json if voice else None)
            or ai_prefs.get("approved_terminology", [])
        ),
        restricted_terminology=list(
            ov.get("restricted_terminology")
            or (voice.restricted_terminology_json if voice else None)
            or ai_prefs.get("restricted_terminology", [])
        ),
        preferred_ctas=list(
            ov.get("preferred_ctas")
            or (voice.preferred_ctas_json if voice else None)
            or ai_prefs.get("preferred_ctas", [])
        ),
        approved_claims=list(
            ov.get("approved_claims")
            or (voice.approved_claims_json if voice else None)
            or ai_prefs.get("approved_claims", [])
        ),
        products_and_services=products_list,
        branch_info=branch_data,
        brand_assets=[
            {
                "id": str(a.id),
                "asset_name": a.asset_name,
                "asset_type": str(a.asset_type),
                "asset_url": a.asset_url,
            }
            for a in assets[:10]
        ],
        brand_voice_profile_id=voice.id if voice else None,
    )
    return ctx
