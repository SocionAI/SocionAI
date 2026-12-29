# ADR-0008: AI Content Generation & Creative Studio (`ai_engine`) & FinOps Settlement

**Status:** Accepted  
**Date:** 2026-11-27  
**Alembic Revision:** `20261125_0017_ai_creative_studio_schema.py`

---

## Context

Prompt 27 requires an enterprise multi-tenant **AI Content Generation & Creative Studio** integrating Gemini, OpenAI, Anthropic, Stability AI, and Replicate behind a vendor-independent gateway while honoring SocionAI's strict modular monolith boundaries, PostgreSQL RLS multi-tenancy, AES-256-GCM secret protection, Silo/MinIO object storage, two-phase billing quotas, and strict honesty constraints regarding pricing, video synthesis, WhatsApp approvals, and human draft review.

## Decision

1. **Dedicated Modular Monolith Package (`apps/backend/app/modules/ai_engine/`):**
   - Cleanly separates 4 global catalog tables (`ai_providers`, `ai_models`, `ai_model_capabilities`, `ai_system_prompt_templates`) from 11 tenant-scoped tables enforcing `ENABLE + FORCE ROW LEVEL SECURITY` (`organization_id`), composite `(organization_id, created_at DESC)` indexes, and B-tree foreign key indexes.
   - Reuses existing `business` public domain services via `brand_context.py` without touching internal tables or leaking SocionAI corporate branding into customer prompts.
2. **Confidential System Prompts & Guardrails:**
   - Built-in and tenant `system_instructions` are never exposed in REST responses (`confidential_system_prompt_hidden=True`); tenant-supplied system instructions are AES-256-GCM encrypted at rest.
   - Input screening blocks prompt injection; output screening redacts PII, masks restricted customer terms, flags unverified promotional claims (`#1`, discounts, prices, certifications), enforces character/hashtag caps, and attaches mandatory WhatsApp template disclaimers.
3. **Two-Phase Quota Reservation & Honest Capability/Cost Reporting:**
   - All metered operations invoke `reserve_quota -> execute -> confirm_usage`, calling `release_reservation` in `except` on any failure or unavailable capability so zero quota is consumed unsuccessfully.
   - `AiModel.pricing_verified` defaults to `False` (`estimated_cost_usd=None` until verified rates are set); video rendering fails closed (`422 AI_VIDEO_CAPABILITY_UNAVAILABLE`) unless an enabled video-capable provider + key is explicitly configured.
4. **Silo S3 Storage for Visual Assets:**
   - Binary PNG outputs upload directly to S3/MinIO via `await put_and_get_object(...)`, storing C2PA-style SHA-256 provenance JSON in PostgreSQL and optional links into `BusinessBrandAsset`.

## Consequences

- Zero vendor lock-in: primary/fallback order and per-org encrypted credentials adjust dynamically without code changes.
- Zero false billing or invented USD estimates on unverified pricing catalogs.
- Generated outputs require explicit human review in Customer Portal prior to future publishing integrations.
