# Advanced AI Creative Studio, Brand Asset Management & Enterprise Design Templates Architecture

**Prompt 37 Architecture & Operating Guide**  
**ADR Reference:** [ADR-0032](../adr/0032-advanced-ai-creative-studio-and-brand-assets.md)  
**Migration:** `20261203_0028_creative_studio_brand_assets_schema.py`  

---

## 1. Architectural Overview & Reuse Boundaries

The Prompt 37 module (`apps/backend/app/modules/creative_studio/`) enhances the existing `ai_engine`, `business`, `approvals`, `campaigns`, `publishing`, `billing`, `analytics`, and `core/storage.py` infrastructure in-process without creating duplicate gateways, approval state machines, or campaign schedulers:

- **AI Gateway (`apps/backend/app/modules/ai_engine/`):**
  - Provider capability matrix stored in `AiModelCapability` (`image_generation`, `image_variations`, `image_editing`, `background_removal`, `image_enhancement`, `image_resizing`, `image_expansion`, `design_generation`, `creative_recommendations`).
  - `AiProviderAdapterPort.operate_image` raises `422 AI_CAPABILITY_UNSUPPORTED` by default unless a provider adapter explicitly implements the requested operation (`OpenAiAdapter` -> `VARIATION`, `EDIT`; `StabilityAiAdapter` -> `REMOVE_BACKGROUND`, `ENHANCE_UPSCALE`, `EXPAND_OUTPAINT`, `EDIT`, `VARIATION`). `SandboxDeterministicAiAdapter` enforces the routed provider's capability matrix rather than faking unsupported features.
  - `execute_image_operation_with_failover` inspects `model_supports_capability` and routes only to capable providers/models, recording two-phase FinOps `AiUsageRecord` reservations/settlements.
- **Customer Brand Separation vs SocionAI Platform Brand:**
  - SocionAI visual identity (`.agents/skills/brand-guidelines/SKILL.md`: `#E32200`, `#100D08`, `#FBEEDB`) applies exclusively to SocionAI portal chrome.
  - Customer & agency client brand profiles live in `CreativeBrandGuideline` linked to `business.BrandProfile` (`business_id`, `organization_id`) with dedicated palettes, typography, logo variants, placement rules, spacing rules, visual style, voice/tone, approved messaging, and brand restrictions.
- **Media Storage & Security (`media_processor.py`, `brand_service.py`):**
  - Validates uploads strictly by binary magic bytes (`PNG`, `JPEG`, `WebP`, `GIF`, `SVG`, `PDF`, `WOFF2`, `TTF`, `OTF`), checks EICAR and dangerous file extensions (`SCAN_SKIPPED_UNCONFIGURED` is reported explicitly when no external AV scanner is connected), sanitizes SVG XML (rejecting `script`, `<!DOCTYPE`, `<!ENTITY`, `javascript:`, stripping `on*` handlers and external URLs), deduplicates via SHA-256, and stores private S3 objects accessed via 900-second signed URLs.
  - Asynchronous Celery worker `process_brand_asset_variants_task` (`ai_gen` queue) generates non-destructive PNG 800px previews while preserving originals untouched.
- **Visual Design Editor, Multi-Platform Adaptation & Exports (`exporters.py`, `presets.py`, `CreativeVisualEditor.tsx`):**
  - Structured versioned `canvas_json` document format supporting text/headline/CTA editing, fonts/colors/alignment, brand asset & logo placement, shapes, borders, overlays, layer z-ordering, grid/safe-margin overlays, undo/redo, and immutable version restore.
  - `adapt_canvas_to_format` adapts creative layouts across 11+ configurable platform dimensions (`PLATFORM_FORMAT_CATALOG`), preserves logo/image aspect ratios, scales text safely within safe margins, and flags significant aspect shifts with `needs_manual_review = true`.
  - Exports support server-rendered sanitized SVG, pure-Python `%PDF-1.4`, and PNG, plus magic-byte validated client HTML5 Canvas JPEG/WebP (`422 EXPORT_RENDERER_REQUIRED` when JPEG/WebP is requested server-side without client Canvas bytes). Optional `stage_for_publishing=true` creates a linked `PublishingMediaAsset`.
- **Approvals, Campaigns, Scheduling & Analytics:**
  - `ApprovalTargetType` supports `CREATIVE_DOCUMENT`, `BRAND_ASSET`, and `DESIGN_TEMPLATE` via `approvals/service.py`. Any edit to an `APPROVED` creative document or brand asset automatically creates a new version and reverts approval status to `DRAFT`.
  - `creative_asset_usages`, nullable FKs on `campaign_asset_links`, and `content_schedules.creative_document_id` link creatives and brand assets without duplicating campaign/calendar storage.
  - `/api/v1/creative-studio/analytics` aggregates linked schedule performance metadata and approval turnaround times cleanly, marking unmeasured creatives `UNAVAILABLE` with explicit disclosure.

---

## 2. Database Schema & Row-Level Security (`20261203_0028`)

- **Shared Platform Catalog (1 table):** `creative_system_templates` (13 default categories seeded & admin-governed via `/api/v1/platform/creative-studio/system-templates`).
- **Tenant-Scoped RLS Tables (13 tables, `ENABLE + FORCE ROW LEVEL SECURITY` on `organization_id`):**
  1. `creative_studio_settings`
  2. `creative_brand_guidelines`
  3. `brand_asset_collections`
  4. `creative_brand_assets`
  5. `creative_brand_asset_versions`
  6. `creative_design_templates`
  7. `creative_design_template_versions`
  8. `creative_projects`
  9. `creative_documents`
  10. `creative_document_versions`
  11. `creative_exports`
  12. `creative_asset_usages`
  13. `creative_audit_logs`

---

## 3. API Endpoints (`/api/v1/creative-studio/*` & `/api/v1/platform/creative-studio/*`)

- **Capabilities & Governance:** `GET /formats`, `GET /capabilities/models`, `GET/PATCH /settings`, Admin `GET /platform/creative-studio/system-templates`, `PUT /platform/creative-studio/system-templates/{template_key}`.
- **Brand Guidelines & Assets:** `GET/POST /brand-guidelines`, `PATCH/DELETE /brand-guidelines/{id}`, `GET/POST /brand-collections`, `GET/POST /brand-assets`, `GET /brand-assets/unused`, `PATCH /brand-assets/{id}`, `POST /brand-assets/{id}/replace`, `GET /brand-assets/{id}/versions`, `POST /brand-assets/{id}/archive|restore`, `GET /brand-assets/{id}/download`, `GET /brand-assets/{id}/usages`.
- **Templates, Projects, Documents & Editor:** `GET/POST /templates`, `PATCH /templates/{id}`, `POST /templates/{id}/duplicate`, `GET /templates/{id}/versions`, `GET/POST /projects`, `PATCH /projects/{id}`, `GET/POST /documents`, `GET/PATCH /documents/{id}`, `GET /documents/{id}/versions`, `POST /documents/{id}/restore/{version}`, `POST /documents/{id}/save-as-template`, `POST /documents/{id}/adapt`.
- **AI Studio, Export, Links & Analytics:** `POST /wizard/generate`, `POST /ai/image-edit`, `POST /ai/recommendations`, `POST /documents/{id}/export`, `GET /exports`, `GET /exports/{export_id}/download`, `POST /documents/{id}/attach-campaign`, `POST /documents/{id}/link-schedule`, `GET /documents/{id}/usages`, `GET /analytics`, `GET /usage`.

---

## 4. Permissions & Plan Entitlements

- **RBAC (`app/core/authorization.py`):** `creative:view`, `creative:create`, `creative:edit`, `creative:delete`, `creative:export`, `creative:templates:manage`, `creative:brand_assets:manage`, `creative:ai_generate`, plus `PlatformPermission.CREATIVE_STUDIO_MANAGE`.
- **Entitlements (`scripts/seed_default_accounts.py`):** `creative.projects.max`, `creative.templates.max`, `creative.ai_edits.monthly`, `creative.exports.monthly`, `brand.assets.max`, `brand.storage.mb`.

---

## 5. User & Admin Operating Summary

- **Customer Web (`apps/web-customer`):** Navigate to **AI Studio -> Design Studio & Brand Assets** (`CreativeStudioWorkspace.tsx`) for Dashboard, 5-step **AI Creative Wizard**, **Visual Design Editor**, **Design Templates** gallery, **Brand Assets** library, **Brand Guidelines**, **Projects & History**, and **Exports, Usage & Analytics**.
- **Admin Web (`apps/web-admin`):** Open **Creative Governance** (`AdminCreativeStudioPanel.tsx`) to inspect AI provider creative capabilities and manage built-in system design templates across all 13 template categories.
- **Mobile (`apps/mobile`):** Open the **Creative** tab (`apps/mobile/app/(tabs)/creative.tsx`) for Creative Studio KPIs, creative documents with quick approval submission, brand asset metadata, and system/tenant design templates.
