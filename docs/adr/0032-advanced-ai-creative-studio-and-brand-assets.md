# ADR-0032: Advanced AI Creative Studio, Brand Asset Management & Enterprise Design Templates

**Status:** Accepted  
**Date:** 2026-12-03  
**Module:** `apps/backend/app/modules/creative_studio/` & `apps/backend/app/modules/ai_engine/`  
**Migration:** `20261203_0028_creative_studio_brand_assets_schema.py`  

## Context

Prompt 37 enhances SocionAI's existing AI Creative Studio (`ai_engine`), Brand Profile & Voice system (`business`), Media Storage (`core/storage.py`), Approvals (`approvals`), Campaigns (`campaigns`), Content Calendar (`publishing`), Billing (`billing`), Analytics (`analytics`), and Admin Governance without duplicating upstream engines or fabricating unsupported AI provider capabilities, AV malware clearance, or unmeasured performance metrics.

## Decisions

1. **Modular `creative_studio` Domain & Forced RLS Isolation (`20261203_0028`):**
   - Introduce `apps/backend/app/modules/creative_studio/` with 1 shared read-only catalog (`creative_system_templates` managed via platform admin governance) and 13 tenant-scoped tables (`creative_studio_settings`, `creative_brand_guidelines`, `brand_asset_collections`, `creative_brand_assets`, `creative_brand_asset_versions`, `creative_design_templates`, `creative_design_template_versions`, `creative_projects`, `creative_documents`, `creative_document_versions`, `creative_exports`, `creative_asset_usages`, `creative_audit_logs`) enforcing `organization_id`, PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`app.current_organization_id`), foreign-key B-tree indexes, and composite `(organization_id, created_at DESC)` indexes.
   - Add nullable cross-module foreign keys `creative_project_id`, `creative_document_id`, and `brand_asset_id` on `campaign_asset_links`, plus `creative_document_id` on `content_schedules`, instead of duplicating campaign or scheduler tables.
   - Register 8 atomic `creative:*` permissions + `PlatformPermission.CREATIVE_STUDIO_MANAGE` in `app/core/authorization.py`, and 6 billing entitlements (`creative.*`, `brand.*`) in `scripts/seed_default_accounts.py`.

2. **Strict Capability-Gated AI Gateway (`ai_engine`):**
   - Extend `AiProviderAdapterPort` with `AiImageEditOperation` (`VARIATION`, `EDIT`, `REMOVE_BACKGROUND`, `ENHANCE_UPSCALE`, `RESIZE`, `EXPAND_OUTPAINT`) and `OPERATION_CAPABILITY_MAP`.
   - Implement explicit capability gating across adapters (`OpenAiAdapter` -> `VARIATION`/`EDIT`; `StabilityAiAdapter` -> `REMOVE_BACKGROUND`/`ENHANCE_UPSCALE`/`EXPAND_OUTPAINT`/`EDIT`/`VARIATION`; `SandboxDeterministicAiAdapter` enforces the routed provider's capability matrix) and return HTTP `422 AI_CAPABILITY_UNSUPPORTED` whenever an operation is requested from an incapable provider/model.
   - Use two-phase FinOps `reserve_quota` / `confirm_usage` / `release_reservation` settlement and human-in-the-loop review prior to publishing.

3. **Pure-Python Secure Media Processing, SVG Sanitization & Export Honesty:**
   - Validate all uploaded brand assets using binary magic-byte detection (`PNG`, `JPEG`, `WebP`, `GIF`, `SVG`, `PDF`, `WOFF2`, `TTF`, `OTF`), EICAR & prohibited extension checks (honestly tagging `SCAN_SKIPPED_UNCONFIGURED` when no AV daemon is present), XML/SVG XSS sanitization (blocking `script`/`DOCTYPE`/`ENTITY`/`javascript:`, stripping `on*` handlers and remote URLs), SHA-256 deduplication, immutable version snapshots, and pure-Python PNG thumbnail generation stored via private S3 keys + short-lived signed URLs (`900s`).
   - Implement structured JSON `canvas_json` document storage and interactive HTML5 Visual Design Editor (`CreativeVisualEditor.tsx`) with Undo/Redo, safe margins, grid alignment, multi-platform adaptation (`adapt_canvas_to_format` with mandatory `needs_manual_review` on aspect distortion), server-side SVG / `%PDF-1.4` / PNG export, and magic-byte validated Canvas JPEG/WebP exports (`422 EXPORT_RENDERER_REQUIRED` when client bytes are omitted for raster JPEG/WebP).

4. **Customer Brand Identity Separation & Approval Invalidation:**
   - Keep SocionAI's platform branding (`.agents/skills/brand-guidelines/SKILL.md`) strictly isolated to SocionAI portals (`#E32200`, `#100D08`, `#FBEEDB`), while `CreativeBrandGuideline` stores per-customer brand palettes, typography, logo placement rules, voice/tone, approved messaging, and restrictions synchronized with `business.BrandProfile`.
   - Integrate `CREATIVE_DOCUMENT`, `BRAND_ASSET`, and `DESIGN_TEMPLATE` into `approvals.service` (`_load_submission_target` + `_sync_linked_targets_after_transition`) and automatically revert `APPROVED` creatives to `DRAFT` with a new version number upon edit.

## Consequences

- Tenant and agency-client (`restricted_business_ids`) isolation holds across uploads, templates, guidelines, documents, exports, and analytics.
- Unsupported AI editing capabilities, missing AV signature engines, server-side raster gaps without Pillow, and unmeasured creative analytics (`UNAVAILABLE`) are surfaced explicitly instead of silently faked.
