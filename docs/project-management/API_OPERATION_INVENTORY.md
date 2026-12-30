# API operation inventory

Snapshot of the running DEV OpenAPI schema. This lists registered operations and their descriptions. Registration alone does not establish end-to-end verification.

Baseline commit: `b587115`. Workspace contains uncommitted changes. Captured 2026-12-30 UTC.
**908 paths, 1133 operations, 41 groups.**

Source: local DEV `/openapi.json`. For request schemas, response schemas and authentication details, use [the local API documentation](http://localhost:8000/docs).

## Operations

### Admin Creative Studio Governance

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/creative-studio/system-templates` | Admin: List Built-In System Design Templates |
| PUT | `/api/v1/platform/creative-studio/system-templates/{template_key}` | Admin: Create or Update Built-In System Design Template |

### Admin SEO & Crawler Governance

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/admin/seo/overview` | Admin Seo Overview Endpoint |

### AI Creative Studio

| Method | Path | Operation |
| --- | --- | --- |
| PUT | `/api/v1/ai/admin/models/{model_id}` | Update Platform AI Model Activation & Modality Default (Admin) |
| GET | `/api/v1/ai/admin/overview` | Platform Admin Global AI Provider Catalog, Model Readiness & Aggregate Totals |
| PUT | `/api/v1/ai/admin/providers/{provider_key}` | Update Platform AI Provider Configuration, Priority, Timeouts & Vault Key (Admin) |
| POST | `/api/v1/ai/admin/providers/{provider_key}/test` | Test Platform AI Provider Connectivity (Admin) |
| POST | `/api/v1/ai/assistant/chat` | Run Specialized 7-Mode AI Assistant & Instant FAQ |
| GET | `/api/v1/ai/audit-logs` | List Tenant AI Audit Logs |
| GET | `/api/v1/ai/brand-voices` | List Customer Brand Voice Profiles |
| POST | `/api/v1/ai/brand-voices` | Create Customer Brand Voice Profile |
| DELETE | `/api/v1/ai/brand-voices/{voice_id}` | Soft-Delete Brand Voice Profile |
| PATCH | `/api/v1/ai/brand-voices/{voice_id}` | Update Customer Brand Voice Profile |
| GET | `/api/v1/ai/businesses/{business_id}/brand-context` | Preview Assembled Customer Brand Context (Strictly Isolated from SocionAI Identity) |
| GET | `/api/v1/ai/contents` | Search & Filter AI Content Library Drafts |
| DELETE | `/api/v1/ai/contents/{content_id}` | Soft-Delete Creative Studio Draft |
| PATCH | `/api/v1/ai/contents/{content_id}` | Update Draft Copy, Tags, Favorite Flag, Folder or Status |
| POST | `/api/v1/ai/contents/{content_id}/duplicate` | Duplicate Saved Creative Studio Draft for Reuse |
| POST | `/api/v1/ai/contents/{content_id}/refine` | Refine Draft (Rewrite, Shorten, Expand, Translate, Hashtags, SEO, CTA, Adapt Platform) |
| POST | `/api/v1/ai/contents/{content_id}/restore` | Restore Draft to Prior Immutable Version |
| GET | `/api/v1/ai/contents/{content_id}/versions` | List Immutable Version History for Draft |
| GET | `/api/v1/ai/folders` | List Content Library Folders |
| POST | `/api/v1/ai/folders` | Create Content Library Folder |
| DELETE | `/api/v1/ai/folders/{folder_id}` | Soft-Delete Content Library Folder |
| PATCH | `/api/v1/ai/folders/{folder_id}` | Update Content Library Folder |
| POST | `/api/v1/ai/generate/copy` | Generate AI Social Posts, Blogs, SEO Copy, WhatsApp Drafts or Video Scripts |
| POST | `/api/v1/ai/generate/image` | Generate Creative Image Assets Stored in Silo S3/MinIO with C2PA Provenance |
| POST | `/api/v1/ai/generate/image-prompt` | Enhance Visual Concept Using Customer Brand Palette & Format Preset |
| POST | `/api/v1/ai/generate/video` | Submit AI Video Generation Request (Only When Supported Video Provider Configured) |
| GET | `/api/v1/ai/jobs` | List Recent AI Generation Jobs |
| GET | `/api/v1/ai/jobs/{job_id}` | Get AI Generation Job Status & Failover Trail |
| GET | `/api/v1/ai/knowledge-bases` | List Tenant RAG Knowledge Bases |
| POST | `/api/v1/ai/knowledge-bases` | Create Tenant RAG Knowledge Base |
| GET | `/api/v1/ai/knowledge-bases/{kb_id}/documents` | List Documents in Knowledge Base |
| POST | `/api/v1/ai/knowledge-bases/{kb_id}/documents` | Ingest & Vector-Chunk Document into Knowledge Base |
| POST | `/api/v1/ai/knowledge-bases/{kb_id}/query` | Query Knowledge Base via Cosine Vector Similarity |
| GET | `/api/v1/ai/marketplace` | List AI Marketplace Agents & Prompt Packs |
| POST | `/api/v1/ai/marketplace/{item_id}/install` | Install AI Marketplace Item for Tenant |
| DELETE | `/api/v1/ai/marketplace/{item_id}/uninstall` | Uninstall AI Marketplace Item for Tenant |
| GET | `/api/v1/ai/media` | List Generated AI Images & Media Assets |
| DELETE | `/api/v1/ai/media/{media_id}` | Soft-Delete Generated Media Asset |
| POST | `/api/v1/ai/media/{media_id}/save-to-brand-assets` | Save Generated AI Image into Customer Business Brand Assets |
| GET | `/api/v1/ai/prompts` | List Custom & Built-in Prompt Templates (Confidential System Prompts Redacted) |
| POST | `/api/v1/ai/prompts` | Create Versioned Custom AI Prompt Template |
| DELETE | `/api/v1/ai/prompts/{prompt_id}` | Soft-Delete Custom Prompt Template |
| PATCH | `/api/v1/ai/prompts/{prompt_id}` | Update Prompt Template (Appends New Immutable Version) |
| POST | `/api/v1/ai/prompts/{prompt_id}/rollback` | Roll Back Prompt Template Active Version |
| POST | `/api/v1/ai/prompts/{prompt_id}/test` | Dry-Run Prompt Template Against Brand Context & Guardrails |
| GET | `/api/v1/ai/prompts/{prompt_id}/versions` | List Version History for Custom Prompt Template |
| GET | `/api/v1/ai/providers` | List Registered AI Providers, Capabilities & Tenant Config Status |
| PUT | `/api/v1/ai/providers/{provider_key}` | Configure Encrypted AI Provider Key, Timeouts & Fallback Priority |
| POST | `/api/v1/ai/providers/{provider_key}/test` | Test AI Provider API Key & Endpoint Health |
| GET | `/api/v1/ai/usage` | Get AI FinOps Token, Media & Verified-Cost Usage Summary |

### AI Creative Studio & Brand Assets

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/creative-studio/ai/image-edit` | Capability-Gated AI Image Variation / Edit / Bg Removal / Upscale / Outpaint |
| POST | `/api/v1/creative-studio/ai/recommendations` | Generate Brand-Aligned AI Creative Recommendations |
| GET | `/api/v1/creative-studio/analytics` | Get Creative Performance & Reuse Analytics |
| GET | `/api/v1/creative-studio/brand-assets` | Search, Filter, Sort & Paginate Centralized Brand Assets |
| POST | `/api/v1/creative-studio/brand-assets` | Upload & Validate Brand Asset (Magic-Byte, SVG Sanitized, S3 Private) |
| GET | `/api/v1/creative-studio/brand-assets/unused` | Identify Unused Brand Assets |
| PATCH | `/api/v1/creative-studio/brand-assets/{asset_id}` | Update Brand Asset Metadata |
| POST | `/api/v1/creative-studio/brand-assets/{asset_id}/archive` | Archive Brand Asset |
| GET | `/api/v1/creative-studio/brand-assets/{asset_id}/download` | Authenticated Brand Asset Download (Enforces Tenant & Business RBAC) |
| POST | `/api/v1/creative-studio/brand-assets/{asset_id}/replace` | Replace Brand Asset Binary Creating New Version |
| POST | `/api/v1/creative-studio/brand-assets/{asset_id}/restore` | Restore Archived Brand Asset |
| GET | `/api/v1/creative-studio/brand-assets/{asset_id}/usages` | Track Where Brand Asset Is Used |
| GET | `/api/v1/creative-studio/brand-assets/{asset_id}/versions` | List Brand Asset Version History |
| GET | `/api/v1/creative-studio/brand-collections` | List Brand Asset Collections / Folders |
| POST | `/api/v1/creative-studio/brand-collections` | Create Brand Asset Collection / Folder |
| GET | `/api/v1/creative-studio/brand-guidelines` | List Customer Brand Guideline Profiles |
| POST | `/api/v1/creative-studio/brand-guidelines` | Create Customer Brand Guideline Profile |
| DELETE | `/api/v1/creative-studio/brand-guidelines/{guideline_id}` | Delete Customer Brand Guideline Profile |
| PATCH | `/api/v1/creative-studio/brand-guidelines/{guideline_id}` | Update Customer Brand Guideline Profile |
| GET | `/api/v1/creative-studio/capabilities/models` | List AI Models Filtered by Supported Creative Capability |
| GET | `/api/v1/creative-studio/documents` | List Creative Visual Documents |
| POST | `/api/v1/creative-studio/documents` | Create Creative Visual Document (Blank or From Template) |
| GET | `/api/v1/creative-studio/documents/{document_id}` | Get Creative Visual Document |
| PATCH | `/api/v1/creative-studio/documents/{document_id}` | Save Creative Visual Document Edits (Creates Immutable Version & Re-Validates Approval) |
| POST | `/api/v1/creative-studio/documents/{document_id}/adapt` | Adapt Creative Into Multi-Platform Format Variants (Requires Review) |
| POST | `/api/v1/creative-studio/documents/{document_id}/attach-campaign` | Attach Creative Document to Campaign |
| POST | `/api/v1/creative-studio/documents/{document_id}/export` | Export Creative Document (PNG, JPEG, WebP, SVG, PDF) with History & Signed Download |
| POST | `/api/v1/creative-studio/documents/{document_id}/link-schedule` | Associate Creative Document with Content Calendar Schedule |
| POST | `/api/v1/creative-studio/documents/{document_id}/restore/{version_number}` | Restore Creative Document to Prior Version |
| POST | `/api/v1/creative-studio/documents/{document_id}/save-as-template` | Save Visual Creative Document as Reusable Design Template |
| GET | `/api/v1/creative-studio/documents/{document_id}/usages` | View Where Creative Document Is Used |
| GET | `/api/v1/creative-studio/documents/{document_id}/versions` | List Creative Document Version History |
| GET | `/api/v1/creative-studio/exports` | List Creative Export History |
| GET | `/api/v1/creative-studio/exports/{export_id}/download` | Authenticated Creative Export Download |
| GET | `/api/v1/creative-studio/formats` | List Configurable Platform Creative Dimensions & Aspect Ratios |
| GET | `/api/v1/creative-studio/projects` | List Creative Projects |
| POST | `/api/v1/creative-studio/projects` | Create Creative Project |
| PATCH | `/api/v1/creative-studio/projects/{project_id}` | Update Creative Project |
| GET | `/api/v1/creative-studio/settings` | Get Organization Creative Studio Policy & Upload Settings |
| PATCH | `/api/v1/creative-studio/settings` | Update Organization Creative Studio Settings (Authorized Admins Only) |
| GET | `/api/v1/creative-studio/templates` | Browse System & Tenant Design Templates |
| POST | `/api/v1/creative-studio/templates` | Create Tenant-Owned Design Template |
| PATCH | `/api/v1/creative-studio/templates/{template_id}` | Customize or Update Tenant Design Template |
| POST | `/api/v1/creative-studio/templates/{template_id}/duplicate` | Duplicate System or Tenant Template into Editable Tenant Copy |
| GET | `/api/v1/creative-studio/templates/{template_id}/versions` | List Tenant Design Template Version History |
| GET | `/api/v1/creative-studio/usage` | Get Creative Studio Quotas, Storage & Metering Dashboard |
| POST | `/api/v1/creative-studio/wizard/generate` | Run Brand-Governed Creative Generation Wizard |

### Background Jobs

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/jobs/sample` | Submit Sample Background Job |
| GET | `/api/v1/jobs/sample/{job_id}` | Get Job Status & Result |

### Brand & White-Label

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/branding/tenant` | Get current organization white-label branding override |
| PUT | `/api/v1/branding/tenant` | Update organization white-label branding override |
| GET | `/api/v1/platform/branding/draft` | Get current Admin Brand Studio draft |
| PUT | `/api/v1/platform/branding/draft` | Save Admin Brand Studio draft |
| POST | `/api/v1/platform/branding/publish` | Publish Admin Brand Studio draft live across all portals |
| POST | `/api/v1/platform/branding/rollback/{version}` | Rollback published brand configuration to a prior version |
| GET | `/api/v1/platform/branding/versions` | List Admin Brand Studio version history |
| GET | `/api/v1/public/bootstrap` | Resolve active platform or white-label tenant brand configuration |

### Business Operations Suite

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/business-ops/appointments` | List Appointments Endpoint |
| POST | `/api/v1/business-ops/appointments` | Create Appointment Endpoint |
| PATCH | `/api/v1/business-ops/appointments/{appointment_id}/status` | Update Appointment Status Endpoint |
| GET | `/api/v1/business-ops/calls` | List Calls Endpoint |
| POST | `/api/v1/business-ops/calls` | Create Call Record Endpoint |
| GET | `/api/v1/business-ops/orders` | List Orders Endpoint |
| POST | `/api/v1/business-ops/orders` | Create Order Endpoint |
| GET | `/api/v1/business-ops/review-requests` | List Review Requests Endpoint |
| POST | `/api/v1/business-ops/review-requests` | Create Review Request Endpoint |

### Business Profile & Multi-Location Management

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/businesses` | List Accessible Businesses |
| POST | `/api/v1/businesses` | Create Business Profile |
| GET | `/api/v1/businesses/categories` | List Business Categories |
| POST | `/api/v1/businesses/categories` | Create Business Category |
| PATCH | `/api/v1/businesses/categories/{category_id}` | Update or Activate/Deactivate Business Category |
| GET | `/api/v1/businesses/industries` | List Business Industries |
| POST | `/api/v1/businesses/industries` | Create Business Industry |
| PATCH | `/api/v1/businesses/industries/{industry_id}` | Update or Activate/Deactivate Business Industry |
| POST | `/api/v1/businesses/taxonomy/seed` | Seed Standard Business Taxonomy |
| GET | `/api/v1/businesses/{business_id}` | Get Business Profile Details |
| PATCH | `/api/v1/businesses/{business_id}` | Update Business Profile |
| POST | `/api/v1/businesses/{business_id}/activate` | Activate Business Profile |
| POST | `/api/v1/businesses/{business_id}/archive` | Archive / Soft-Delete Business |
| GET | `/api/v1/businesses/{business_id}/audit-logs` | List Business Audit Events |
| GET | `/api/v1/businesses/{business_id}/brand` | Get Business Brand Profile (Customer Brand) |
| PUT | `/api/v1/businesses/{business_id}/brand` | Update Business Brand Profile |
| GET | `/api/v1/businesses/{business_id}/brand/assets` | List Business Brand Assets |
| POST | `/api/v1/businesses/{business_id}/brand/assets` | Upload / Register Business Brand Asset |
| DELETE | `/api/v1/businesses/{business_id}/brand/assets/{asset_id}` | Delete Brand Asset |
| POST | `/api/v1/businesses/{business_id}/deactivate` | Deactivate Business Profile |
| GET | `/api/v1/businesses/{business_id}/hours` | Get Primary Branch Operating Hours |
| GET | `/api/v1/businesses/{business_id}/integrations` | List External Platform Integration Readiness Metadata |
| PUT | `/api/v1/businesses/{business_id}/integrations` | Register External Platform Integration Placeholder (No Tokens) |
| GET | `/api/v1/businesses/{business_id}/locations` | List & Search Branches for Business |
| POST | `/api/v1/businesses/{business_id}/locations` | Create Branch / Location (Quota Checked) |
| GET | `/api/v1/businesses/{business_id}/locations/{location_id}` | Get Branch Details |
| PATCH | `/api/v1/businesses/{business_id}/locations/{location_id}` | Update Branch Details & Primary Flag |
| POST | `/api/v1/businesses/{business_id}/locations/{location_id}/archive` | Archive / Soft-Delete Branch |
| GET | `/api/v1/businesses/{business_id}/locations/{location_id}/hours` | Get Branch Operating Hours |
| PUT | `/api/v1/businesses/{business_id}/locations/{location_id}/hours` | Set Weekly Operating Hours (Split Shifts, 24h) |
| GET | `/api/v1/businesses/{business_id}/locations/{location_id}/hours/status` | Get Timezone-Aware Current Open/Closed Operating Status |
| GET | `/api/v1/businesses/{business_id}/locations/{location_id}/products` | List Branch Catalogue with Local Price & Availability Overrides Applied |
| PUT | `/api/v1/businesses/{business_id}/locations/{location_id}/products/{product_id}/override` | Set Branch Product Price or Availability Override |
| POST | `/api/v1/businesses/{business_id}/locations/{location_id}/set-primary` | Designate Branch as Business Primary Location |
| GET | `/api/v1/businesses/{business_id}/locations/{location_id}/special-hours` | List Branch Special Hours & Holiday Closures |
| POST | `/api/v1/businesses/{business_id}/locations/{location_id}/special-hours` | Add Holiday Closure or Special Hours |
| GET | `/api/v1/businesses/{business_id}/members` | List Business and Branch Members |
| POST | `/api/v1/businesses/{business_id}/members` | Assign User to Business or Branch |
| DELETE | `/api/v1/businesses/{business_id}/members/{assignment_id}` | Remove Member Assignment |
| GET | `/api/v1/businesses/{business_id}/product-categories` | List Catalogue Product Categories |
| POST | `/api/v1/businesses/{business_id}/product-categories` | Create Catalogue Product Category |
| GET | `/api/v1/businesses/{business_id}/products` | List Catalogue Products and Services |
| POST | `/api/v1/businesses/{business_id}/products` | Create Catalogue Product or Service |
| DELETE | `/api/v1/businesses/{business_id}/products/{product_id}` | Delete Catalogue Product or Service |
| GET | `/api/v1/businesses/{business_id}/products/{product_id}` | Get Catalogue Product / Service by ID |
| PATCH | `/api/v1/businesses/{business_id}/products/{product_id}` | Update Catalogue Product or Service |
| POST | `/api/v1/businesses/{business_id}/restore` | Restore Archived Business (Quota Re-verified) |
| GET | `/api/v1/businesses/{business_id}/services` | List Business Services |
| POST | `/api/v1/businesses/{business_id}/services` | Create Business Service Item |
| POST | `/api/v1/businesses/{business_id}/verification` | Submit Business Verification Request |
| GET | `/api/v1/businesses/{business_id}/verification/history` | List Business Verification Transition History |
| POST | `/api/v1/businesses/{business_id}/verification/review` | Admin Review Verification Request (VERIFIED / REJECTED) |

### Campaign Management & Orchestration

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/campaigns` | List Campaigns |
| POST | `/api/v1/campaigns` | Create Campaign |
| GET | `/api/v1/campaigns/analytics/export` | Export Campaign Reports |
| GET | `/api/v1/campaigns/analytics/summary` | Get Organization Campaign Analytics |
| GET | `/api/v1/campaigns/audiences` | List Audience Segments |
| POST | `/api/v1/campaigns/audiences` | Create Audience Segment |
| GET | `/api/v1/campaigns/calendar` | Get Campaign Calendar |
| GET | `/api/v1/campaigns/dashboard` | Get Campaign Dashboard |
| GET | `/api/v1/campaigns/objectives` | Get Campaign Objectives And Capabilities |
| DELETE | `/api/v1/campaigns/{campaign_id}` | Delete Campaign |
| GET | `/api/v1/campaigns/{campaign_id}` | Get Campaign Detail |
| PATCH | `/api/v1/campaigns/{campaign_id}` | Update Campaign |
| GET | `/api/v1/campaigns/{campaign_id}/analytics` | Get Single Campaign Analytics |
| POST | `/api/v1/campaigns/{campaign_id}/assets` | Attach Campaign Asset |
| DELETE | `/api/v1/campaigns/{campaign_id}/assets/{asset_id}` | Remove Campaign Asset |
| POST | `/api/v1/campaigns/{campaign_id}/audiences/attach` | Attach Campaign Audience |
| PUT | `/api/v1/campaigns/{campaign_id}/budget` | Update Campaign Budget |
| POST | `/api/v1/campaigns/{campaign_id}/channels` | Attach Campaign Channel |
| DELETE | `/api/v1/campaigns/{campaign_id}/channels/{channel_id}` | Remove Campaign Channel |
| POST | `/api/v1/campaigns/{campaign_id}/clone` | Clone Campaign |
| POST | `/api/v1/campaigns/{campaign_id}/comments` | Add Campaign Comment |
| POST | `/api/v1/campaigns/{campaign_id}/metrics/sync` | Sync Campaign Metrics |
| POST | `/api/v1/campaigns/{campaign_id}/submit-approval` | Submit Campaign Approval |
| POST | `/api/v1/campaigns/{campaign_id}/tasks` | Create Campaign Task |
| PATCH | `/api/v1/campaigns/{campaign_id}/tasks/{task_id}` | Update Campaign Task |
| POST | `/api/v1/campaigns/{campaign_id}/transition` | Transition Campaign Status |
| POST | `/api/v1/campaigns/{campaign_id}/utms` | Create Campaign Utm |

### Consolidated Analytics & BI

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/analytics/agency-locations` | Get Agency Locations Analytics |
| GET | `/api/v1/analytics/campaigns` | Get Campaigns Bi Analytics |
| GET | `/api/v1/analytics/catalog` | Get Analytics Catalog |
| GET | `/api/v1/analytics/content` | Get Content Bi Analytics |
| POST | `/api/v1/analytics/content/{post_id}/reuse-candidate` | Mark Content Reuse Candidate |
| GET | `/api/v1/analytics/crm` | Get Crm Bi Analytics |
| GET | `/api/v1/analytics/dashboard` | Get Unified Analytics Dashboard |
| GET | `/api/v1/analytics/insights` | List Ai Bi Insights |
| POST | `/api/v1/analytics/insights/generate` | Generate Ai Bi Insight |
| GET | `/api/v1/analytics/marketing-score` | Compute Tenant Marketing Score & Action Plan |
| GET | `/api/v1/analytics/platforms/{provider_key}` | Get Platform Analytics Report |
| GET | `/api/v1/analytics/settings` | Get Analytics Settings |
| PATCH | `/api/v1/analytics/settings` | Patch Analytics Settings |
| POST | `/api/v1/analytics/sync` | Trigger Analytics Sync |
| GET | `/api/v1/analytics/sync-runs` | List Analytics Sync Runs |

### Content Approvals & Collaboration

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/approvals/audit-logs` | List Immutable Approval Audit Logs |
| GET | `/api/v1/approvals/audit-logs/export` | Export Approval Audit History as CSV |
| GET | `/api/v1/approvals/comments` | List Threaded Collaboration Comments |
| POST | `/api/v1/approvals/comments` | Create Review / General / Revision Comment with @Mentions |
| DELETE | `/api/v1/approvals/comments/{comment_id}` | Soft Delete Collaboration Comment |
| PATCH | `/api/v1/approvals/comments/{comment_id}` | Edit Collaboration Comment (With Edit History) |
| POST | `/api/v1/approvals/comments/{comment_id}/resolve` | Resolve or Reopen Discussion Comment Thread |
| GET | `/api/v1/approvals/delegations` | List Approval Delegations |
| POST | `/api/v1/approvals/delegations` | Create Bounded Reviewer Delegation |
| POST | `/api/v1/approvals/delegations/{delegation_id}/revoke` | Revoke Approval Delegation |
| GET | `/api/v1/approvals/instances` | List Content Approval Instances |
| POST | `/api/v1/approvals/instances/submit` | Submit Content for Approval |
| GET | `/api/v1/approvals/instances/{instance_id}` | Get Full Approval Review Detail, Versions & Timeline |
| POST | `/api/v1/approvals/instances/{instance_id}/act` | Approve, Reject, or Request Revision on Approval Instance |
| POST | `/api/v1/approvals/instances/{instance_id}/reassign` | Reassign Pending Approval Task |
| POST | `/api/v1/approvals/instances/{instance_id}/resubmit` | Resubmit Updated Content Version After Revision Request |
| POST | `/api/v1/approvals/instances/{instance_id}/reviewers` | Add Optional/Ad-Hoc Reviewer to Active Stage |
| DELETE | `/api/v1/approvals/instances/{instance_id}/reviewers/{task_id}` | Remove Permitted Reviewer Task From Stage |
| GET | `/api/v1/approvals/instances/{instance_id}/versions/compare` | Compare Two Versions of Reviewed Content |
| POST | `/api/v1/approvals/instances/{instance_id}/versions/{version_number}/restore` | Restore Previous Content Version |
| POST | `/api/v1/approvals/instances/{instance_id}/withdraw` | Withdraw Content From Approval |
| GET | `/api/v1/approvals/mentions/candidates` | List Authorized Organization Members Available for @Mentions |
| GET | `/api/v1/approvals/metrics` | Get Approval SLA, Turnaround & Bottleneck Metrics |
| GET | `/api/v1/approvals/tasks` | Centralized Approval Task Inbox |
| POST | `/api/v1/approvals/tasks/bulk` | Execute Guarded Bulk Approval Actions |
| GET | `/api/v1/approvals/workflows` | List Approval Workflows |
| POST | `/api/v1/approvals/workflows` | Create Approval Workflow |
| POST | `/api/v1/approvals/workflows/from-template/{template_key}` | Instantiate Approval Workflow From Template |
| GET | `/api/v1/approvals/workflows/templates` | List Built-in Workflow Templates |
| POST | `/api/v1/approvals/workflows/validate` | Validate Approval Workflow Definition |
| DELETE | `/api/v1/approvals/workflows/{workflow_id}` | Archive Approval Workflow |
| PATCH | `/api/v1/approvals/workflows/{workflow_id}` | Update Approval Workflow |
| GET | `/api/v1/approvals/workflows/{workflow_id}/versions` | List Workflow Immutable Versions |

### Content Calendar & Publishing Scheduler

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/publishing/audit-logs` | List Publishing Audit Logs |
| GET | `/api/v1/publishing/calendar` | Get Calendar View |
| GET | `/api/v1/publishing/destinations` | List Publishable Destinations |
| GET | `/api/v1/publishing/history` | Get Publishing History |
| GET | `/api/v1/publishing/media` | List Media Assets |
| POST | `/api/v1/publishing/media/import-ai` | Import Ai Media Asset |
| POST | `/api/v1/publishing/media/presign` | Presign Media Upload |
| POST | `/api/v1/publishing/media/{media_asset_id}/complete` | Complete Media Upload |
| GET | `/api/v1/publishing/notifications` | List Publishing Notifications |
| POST | `/api/v1/publishing/notifications/read-all` | Mark All Notifications Read |
| POST | `/api/v1/publishing/notifications/{notification_id}/read` | Mark Notification Read |
| GET | `/api/v1/publishing/queue` | List Publishing Queue |
| POST | `/api/v1/publishing/schedules` | Create Schedule |
| GET | `/api/v1/publishing/schedules/{schedule_id}` | Get Schedule |
| PATCH | `/api/v1/publishing/schedules/{schedule_id}` | Update Schedule |
| POST | `/api/v1/publishing/schedules/{schedule_id}/cancel` | Cancel Schedule |
| POST | `/api/v1/publishing/schedules/{schedule_id}/duplicate` | Duplicate Schedule |
| POST | `/api/v1/publishing/schedules/{schedule_id}/pause` | Pause Schedule |
| POST | `/api/v1/publishing/schedules/{schedule_id}/reschedule` | Reschedule Schedule |
| POST | `/api/v1/publishing/schedules/{schedule_id}/resume` | Resume Schedule |
| POST | `/api/v1/publishing/targets/{target_id}/cancel` | Cancel Target |
| POST | `/api/v1/publishing/targets/{target_id}/pause` | Pause Target |
| POST | `/api/v1/publishing/targets/{target_id}/resume` | Resume Target |
| POST | `/api/v1/publishing/targets/{target_id}/retry` | Retry Target |
| POST | `/api/v1/publishing/validate` | Preflight Validate Targets |

### Dynamic CMS

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/blog/posts/{slug}` | Get Blog Draft |
| PUT | `/api/v1/platform/blog/posts/{slug}` | Save Blog Draft |
| POST | `/api/v1/platform/blog/posts/{slug}/publish` | Publish Blog Post |
| GET | `/api/v1/platform/cms/pages` | List all managed CMS pages for Super Admin |
| PUT | `/api/v1/platform/cms/pages/{slug}` | Save a new draft version of a CMS page |
| POST | `/api/v1/platform/cms/pages/{slug}/publish` | Publish latest CMS page draft live |
| GET | `/api/v1/public/blog/posts` | List Public Blog Posts |
| GET | `/api/v1/public/blog/posts/{slug}` | Get Public Blog Post |
| POST | `/api/v1/public/newsletter/subscribe` | Subscribe Newsletter |
| GET | `/api/v1/public/pages/{slug}` | Fetch published dynamic CMS page content & SEO metadata |

### Dynamic Service Registry

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/services/registry` | List all pluggable service adapters for Super Admin configuration |
| PUT | `/api/v1/platform/services/registry/{service_key}` | Enable, disable, set default, or configure a pluggable service adapter |
| GET | `/api/v1/public/enabled-services` | List currently enabled pluggable services across all categories |

### Ecosystem, Low-Code & Sub-Models

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/ecosystem/billing/licenses` | List Licenses |
| POST | `/api/v1/ecosystem/billing/licenses` | Create License |
| POST | `/api/v1/ecosystem/billing/licenses/activate` | Activate License |
| GET | `/api/v1/ecosystem/billing/payment-gateways` | List Payment Gateways |
| POST | `/api/v1/ecosystem/billing/payment-gateways` | Create Payment Gateway |
| GET | `/api/v1/ecosystem/billing/payment-methods` | List Payment Methods |
| POST | `/api/v1/ecosystem/billing/payment-methods` | Create Payment Method |
| GET | `/api/v1/ecosystem/billing/refunds` | List Refunds |
| POST | `/api/v1/ecosystem/billing/refunds` | Create Refund |
| POST | `/api/v1/ecosystem/billing/tax-exemptions` | Create Tax Exemption |
| GET | `/api/v1/ecosystem/billing/tax-rates` | List Tax Rates Endpoint |
| POST | `/api/v1/ecosystem/billing/tax-rates` | Create Tax Rate Endpoint |
| GET | `/api/v1/ecosystem/billing/tax-rules` | List Tax Rules |
| POST | `/api/v1/ecosystem/billing/tax-rules` | Create Tax Rule |
| GET | `/api/v1/ecosystem/billing/upgrade-requests` | List Upgrade Requests |
| POST | `/api/v1/ecosystem/billing/upgrade-requests` | Create Upgrade Request |
| GET | `/api/v1/ecosystem/bookings/calendar-sync` | List Calendar Sync |
| POST | `/api/v1/ecosystem/bookings/calendar-sync` | Create Calendar Sync |
| GET | `/api/v1/ecosystem/bookings/meetings` | List Meeting Configs |
| POST | `/api/v1/ecosystem/bookings/meetings` | Create Meeting Config |
| GET | `/api/v1/ecosystem/bookings/widgets` | List Booking Widgets Endpoint |
| POST | `/api/v1/ecosystem/bookings/widgets` | Create Booking Widget Endpoint |
| GET | `/api/v1/ecosystem/call-queues` | List Call Queues |
| POST | `/api/v1/ecosystem/call-queues` | Create Call Queue |
| GET | `/api/v1/ecosystem/callbacks` | List Callbacks Endpoint |
| POST | `/api/v1/ecosystem/callbacks` | Create Callback Endpoint |
| GET | `/api/v1/ecosystem/collaboration/teams` | List Collab Teams Endpoint |
| POST | `/api/v1/ecosystem/collaboration/teams` | Create Collab Team Endpoint |
| GET | `/api/v1/ecosystem/collaboration/teams/{team_id}/messages` | List Collab Messages Endpoint |
| POST | `/api/v1/ecosystem/collaboration/teams/{team_id}/messages` | Create Collab Message Endpoint |
| GET | `/api/v1/ecosystem/crm/capture-forms` | List Capture Forms |
| POST | `/api/v1/ecosystem/crm/capture-forms` | Create Capture Form |
| GET | `/api/v1/ecosystem/crm/documents` | List Crm Docs |
| POST | `/api/v1/ecosystem/crm/documents` | Create Crm Doc |
| GET | `/api/v1/ecosystem/crm/invoices` | List Invoices |
| POST | `/api/v1/ecosystem/crm/invoices` | Create Invoice |
| GET | `/api/v1/ecosystem/crm/quotations` | List Quotations Endpoint |
| POST | `/api/v1/ecosystem/crm/quotations` | Create Quotation Endpoint |
| GET | `/api/v1/ecosystem/crm/renewals` | List Renewals |
| POST | `/api/v1/ecosystem/crm/renewals` | Create Renewal |
| GET | `/api/v1/ecosystem/crm/routing-rules` | List Routing Rules Endpoint |
| POST | `/api/v1/ecosystem/crm/routing-rules` | Create Routing Rule Endpoint |
| GET | `/api/v1/ecosystem/crm/scoring-rules` | List Scoring Rules |
| POST | `/api/v1/ecosystem/crm/scoring-rules` | Create Scoring Rule |
| GET | `/api/v1/ecosystem/crm/success-plans` | List Success Plans |
| POST | `/api/v1/ecosystem/crm/success-plans` | Create Success Plan |
| GET | `/api/v1/ecosystem/developer/apps` | List Developer Apps Endpoint |
| POST | `/api/v1/ecosystem/developer/apps` | Create Developer App Endpoint |
| GET | `/api/v1/ecosystem/developer/sdks` | List Sdks Endpoint |
| GET | `/api/v1/ecosystem/developer/webhooks` | List Developer Webhooks |
| POST | `/api/v1/ecosystem/developer/webhooks` | Create Developer Webhook |
| GET | `/api/v1/ecosystem/document-intelligence` | List Doc Intel |
| POST | `/api/v1/ecosystem/document-intelligence` | Create Doc Intel |
| GET | `/api/v1/ecosystem/emerging/blockchain-audit` | List Blockchain Audits |
| POST | `/api/v1/ecosystem/emerging/blockchain-audit` | Create Blockchain Audit |
| POST | `/api/v1/ecosystem/emerging/digital-twin` | Create Digital Twin |
| POST | `/api/v1/ecosystem/emerging/iot-telemetry` | Create Iot Telemetry |
| POST | `/api/v1/ecosystem/inbox/merges` | Merge Conversations |
| GET | `/api/v1/ecosystem/inbox/providers` | List Inbox Providers |
| POST | `/api/v1/ecosystem/inbox/providers` | Create Inbox Provider |
| GET | `/api/v1/ecosystem/low-code/components` | List Lowcode Components |
| POST | `/api/v1/ecosystem/low-code/components` | Create Lowcode Component |
| POST | `/api/v1/ecosystem/low-code/executions` | Create Lowcode Execution |
| GET | `/api/v1/ecosystem/marketplace/installations` | List Installations Endpoint |
| POST | `/api/v1/ecosystem/marketplace/installations` | Install Plugin Endpoint |
| GET | `/api/v1/ecosystem/marketplace/plugins` | List Marketplace Plugins Endpoint |
| POST | `/api/v1/ecosystem/marketplace/plugins` | Create Marketplace Plugin Endpoint |
| GET | `/api/v1/ecosystem/marketplace/reviews` | List Plugin Reviews |
| POST | `/api/v1/ecosystem/marketplace/reviews` | Create Plugin Review |
| GET | `/api/v1/ecosystem/reference/localization` | Get Reference Localization |
| POST | `/api/v1/ecosystem/registration-config` | Upsert Registration Config |
| GET | `/api/v1/ecosystem/search/documents` | Query Search Docs Endpoint |
| POST | `/api/v1/ecosystem/search/documents` | Index Search Doc Endpoint |
| GET | `/api/v1/ecosystem/search/saved` | List Saved Searches Endpoint |
| POST | `/api/v1/ecosystem/search/saved` | Create Saved Search Endpoint |
| GET | `/api/v1/ecosystem/voice-ai/interactions` | List Voice Interactions Endpoint |
| POST | `/api/v1/ecosystem/voice-ai/interactions` | Create Voice Interaction Endpoint |
| GET | `/api/v1/ecosystem/workflows` | List Workflows Endpoint |
| POST | `/api/v1/ecosystem/workflows` | Create Workflow Endpoint |
| POST | `/api/v1/ecosystem/workflows/{workflow_id}/execute` | Execute Workflow Endpoint |

### Engagement & Partner Ops

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/engagement/availability` | List Availability Endpoint |
| POST | `/api/v1/engagement/availability` | Create Availability Endpoint |
| GET | `/api/v1/engagement/directories` | List Directories Endpoint |
| PUT | `/api/v1/engagement/directories` | Upsert Directory Endpoint |
| GET | `/api/v1/engagement/health-scores` | List Health Scores Endpoint |
| PUT | `/api/v1/engagement/health-scores` | Upsert Health Score Endpoint |
| GET | `/api/v1/engagement/ivr-queues` | List Ivr Queues Endpoint |
| POST | `/api/v1/engagement/ivr-queues` | Create Ivr Queue Endpoint |
| GET | `/api/v1/engagement/kb` | List Kb Endpoint |
| POST | `/api/v1/engagement/kb` | Create Kb Endpoint |
| GET | `/api/v1/engagement/loyalty` | List Loyalty Endpoint |
| POST | `/api/v1/engagement/loyalty` | Record Loyalty Endpoint |
| GET | `/api/v1/engagement/partner/payouts` | List Partner Payouts Endpoint |
| GET | `/api/v1/engagement/partner/verification-docs` | List Partner Docs Endpoint |
| POST | `/api/v1/engagement/partner/verification-docs` | Submit Partner Doc Endpoint |
| GET | `/api/v1/engagement/tickets` | List Tickets Endpoint |
| POST | `/api/v1/engagement/tickets` | Create Ticket Endpoint |
| POST | `/api/v1/engagement/tickets/{ticket_id}/messages` | Add Ticket Message Endpoint |

### Enterprise BI Report Builder & Delivery

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/reports` | List Bi Reports |
| POST | `/api/v1/reports` | Create Bi Report |
| GET | `/api/v1/reports/executions` | List Bi Report Executions |
| GET | `/api/v1/reports/executions/{execution_id}/download` | Download Bi Report Execution |
| POST | `/api/v1/reports/preview` | Preview Adhoc Report |
| GET | `/api/v1/reports/schedules` | List Bi Scheduled Reports |
| POST | `/api/v1/reports/schedules` | Create Bi Scheduled Report |
| PATCH | `/api/v1/reports/schedules/{schedule_id}` | Update Bi Scheduled Report |
| POST | `/api/v1/reports/schedules/{schedule_id}/execute` | Execute Bi Scheduled Report Now |
| GET | `/api/v1/reports/templates` | List Bi Report Templates |
| DELETE | `/api/v1/reports/{report_id}` | Delete Bi Report |
| GET | `/api/v1/reports/{report_id}` | Get Bi Report |
| PATCH | `/api/v1/reports/{report_id}` | Update Bi Report |
| POST | `/api/v1/reports/{report_id}/export` | Export Saved Bi Report |
| POST | `/api/v1/reports/{report_id}/preview` | Preview Saved Bi Report |

### Enterprise CRM

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/crm/activities` | List Activities Endpoint |
| POST | `/api/v1/crm/activities` | Create Activity Endpoint |
| PATCH | `/api/v1/crm/activities/{activity_id}` | Update Activity Endpoint |
| GET | `/api/v1/crm/admin/overview` | Get Crm Admin Overview Endpoint |
| POST | `/api/v1/crm/ai-assist` | Crm Ai Assist Endpoint |
| GET | `/api/v1/crm/analytics` | Get Crm Analytics Endpoint |
| GET | `/api/v1/crm/assignment-rules` | List Assignment Rules Endpoint |
| POST | `/api/v1/crm/assignment-rules` | Create Assignment Rule Endpoint |
| GET | `/api/v1/crm/audit-logs` | List Crm Audit Logs Endpoint |
| GET | `/api/v1/crm/communications` | List Communications Endpoint |
| POST | `/api/v1/crm/communications/send` | Send Communication Endpoint |
| GET | `/api/v1/crm/companies` | List Companies Endpoint |
| POST | `/api/v1/crm/companies` | Create Company Endpoint |
| PATCH | `/api/v1/crm/companies/{company_id}` | Update Company Endpoint |
| GET | `/api/v1/crm/contacts` | List Contacts Endpoint |
| POST | `/api/v1/crm/contacts` | Create Contact Endpoint |
| GET | `/api/v1/crm/contacts/duplicates` | Detect Duplicates Endpoint |
| GET | `/api/v1/crm/contacts/{contact_id}` | Get Contact Endpoint |
| PATCH | `/api/v1/crm/contacts/{contact_id}` | Update Contact Endpoint |
| GET | `/api/v1/crm/contacts/{contact_id}/consent` | List Contact Consent Endpoint |
| POST | `/api/v1/crm/contacts/{contact_id}/consent` | Record Contact Consent Endpoint |
| POST | `/api/v1/crm/contacts/{contact_id}/merge` | Merge Contacts Endpoint |
| GET | `/api/v1/crm/contacts/{contact_id}/timeline` | Get Contact Timeline Endpoint |
| GET | `/api/v1/crm/custom-fields` | List Custom Fields Endpoint |
| POST | `/api/v1/crm/custom-fields` | Create Custom Field Endpoint |
| GET | `/api/v1/crm/exports` | List Exports Endpoint |
| POST | `/api/v1/crm/exports` | Create Export Endpoint |
| GET | `/api/v1/crm/exports/{export_job_id}/download` | Download Export Endpoint |
| GET | `/api/v1/crm/imports` | List Imports Endpoint |
| POST | `/api/v1/crm/imports/preview` | Preview Import Endpoint |
| POST | `/api/v1/crm/imports/{import_job_id}/execute` | Execute Import Endpoint |
| GET | `/api/v1/crm/inbox/conversations/{conversation_id}/context` | Get Inbox Crm Context Endpoint |
| POST | `/api/v1/crm/inbox/link` | Link Inbox Conversation To Crm Endpoint |
| GET | `/api/v1/crm/lead-sources` | List Lead Sources Endpoint |
| POST | `/api/v1/crm/lead-sources` | Create Lead Source Endpoint |
| GET | `/api/v1/crm/leads` | List Leads Endpoint |
| POST | `/api/v1/crm/leads` | Create Lead Endpoint |
| GET | `/api/v1/crm/leads/{lead_id}` | Get Lead Endpoint |
| PATCH | `/api/v1/crm/leads/{lead_id}` | Update Lead Endpoint |
| POST | `/api/v1/crm/leads/{lead_id}/ai-review` | Confirm Ai Lead Review Endpoint |
| POST | `/api/v1/crm/leads/{lead_id}/ai-score` | Ai Score Lead Endpoint |
| POST | `/api/v1/crm/leads/{lead_id}/convert` | Convert Lead Endpoint |
| GET | `/api/v1/crm/lifecycle-stages` | List Lifecycle Stages Endpoint |
| POST | `/api/v1/crm/lifecycle-stages` | Upsert Lifecycle Stage Endpoint |
| GET | `/api/v1/crm/opportunities` | List Opportunities Endpoint |
| POST | `/api/v1/crm/opportunities` | Create Opportunity Endpoint |
| PATCH | `/api/v1/crm/opportunities/{opportunity_id}` | Update Opportunity Endpoint |
| GET | `/api/v1/crm/opportunities/{opportunity_id}/history` | Get Opportunity History Endpoint |
| POST | `/api/v1/crm/opportunities/{opportunity_id}/move-stage` | Move Opportunity Stage Endpoint |
| GET | `/api/v1/crm/pipelines` | List Pipelines Endpoint |
| POST | `/api/v1/crm/pipelines` | Create Pipeline Endpoint |
| GET | `/api/v1/crm/pipelines/summary` | Get Pipeline Summary Endpoint |
| GET | `/api/v1/crm/scoring-rules` | List Scoring Rules Endpoint |
| POST | `/api/v1/crm/scoring-rules` | Create Scoring Rule Endpoint |
| GET | `/api/v1/crm/segments` | List Segments Endpoint |
| POST | `/api/v1/crm/segments` | Create Segment Endpoint |
| GET | `/api/v1/crm/segments/{segment_id}/history` | Get Segment History Endpoint |
| POST | `/api/v1/crm/segments/{segment_id}/recalculate` | Recalculate Segment Endpoint |
| GET | `/api/v1/crm/settings` | Get Crm Settings Endpoint |
| PATCH | `/api/v1/crm/settings` | Update Crm Settings Endpoint |
| GET | `/api/v1/crm/tags` | List Tags Endpoint |
| POST | `/api/v1/crm/tags` | Create Tag Endpoint |

### Enterprise SEO & SMO

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/seo/ai/optimize` | Ai Optimize Endpoint |
| GET | `/api/v1/seo/audit-schedules` | List Audit Schedules Endpoint |
| POST | `/api/v1/seo/audit-schedules` | Create Audit Schedule Endpoint |
| GET | `/api/v1/seo/audits` | List Audits Endpoint |
| POST | `/api/v1/seo/audits/run` | Run Audit Endpoint |
| GET | `/api/v1/seo/audits/{audit_job_id}` | Get Audit Detail Endpoint |
| GET | `/api/v1/seo/backlink-providers` | List Backlink Providers Endpoint |
| PUT | `/api/v1/seo/backlink-providers` | Upsert Backlink Provider Endpoint |
| GET | `/api/v1/seo/competitors` | List Competitors Endpoint |
| POST | `/api/v1/seo/competitors` | Create Competitor Endpoint |
| POST | `/api/v1/seo/competitors/{competitor_id}/analyze` | Analyze Competitor Endpoint |
| GET | `/api/v1/seo/dashboard` | Get Dashboard |
| GET | `/api/v1/seo/domains` | List Domains Endpoint |
| POST | `/api/v1/seo/domains` | Create Domain Endpoint |
| POST | `/api/v1/seo/domains/{domain_id}/challenge` | Create Domain Challenge Endpoint |
| POST | `/api/v1/seo/domains/{domain_id}/verify` | Verify Domain Endpoint |
| GET | `/api/v1/seo/keyword-groups` | List Keyword Groups Endpoint |
| POST | `/api/v1/seo/keyword-groups` | Create Keyword Group Endpoint |
| GET | `/api/v1/seo/keywords` | List Keywords Endpoint |
| POST | `/api/v1/seo/keywords` | Create Keyword Endpoint |
| PATCH | `/api/v1/seo/keywords/{keyword_id}` | Update Keyword Endpoint |
| POST | `/api/v1/seo/landing-page/analyze` | Analyze Landing Page Endpoint |
| GET | `/api/v1/seo/local-seo` | Local Seo Endpoint |
| GET | `/api/v1/seo/projects` | List Projects Endpoint |
| POST | `/api/v1/seo/projects` | Create Project Endpoint |
| GET | `/api/v1/seo/recommendations` | List Recommendations Endpoint |
| PATCH | `/api/v1/seo/recommendations/{recommendation_id}` | Update Recommendation Endpoint |
| POST | `/api/v1/seo/reports/export` | Export Seo Report Endpoint |
| GET | `/api/v1/seo/settings` | Get Settings Endpoint |
| PUT | `/api/v1/seo/settings` | Update Settings Endpoint |
| GET | `/api/v1/seo/smo` | List Smo Endpoint |
| POST | `/api/v1/seo/smo/analyze` | Analyze Smo Endpoint |
| GET | `/api/v1/seo/websites` | List Websites Endpoint |
| POST | `/api/v1/seo/websites` | Create Website Endpoint |
| PATCH | `/api/v1/seo/websites/{website_id}` | Update Website Endpoint |
| GET | `/api/v1/seo/websites/{website_id}/backlinks` | Get Backlinks Endpoint |
| POST | `/api/v1/seo/websites/{website_id}/keywords/sync` | Sync Keywords Endpoint |
| GET | `/api/v1/seo/websites/{website_id}/search-console` | Get Gsc Performance Endpoint |
| POST | `/api/v1/seo/websites/{website_id}/url-inspect` | Inspect Gsc Url Endpoint |

### External Platform Integrations & OAuth

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/admin/overview` | Platform Admin Sanitized Integration Fleet Overview |
| GET | `/api/v1/integrations/admin/service-connections` | List Platform Service Vault & OAuth App Configurations |
| PUT | `/api/v1/integrations/admin/service-connections/{service_key}` | Update Platform Service Configuration & Encrypted Secrets (AES-256-GCM) |
| POST | `/api/v1/integrations/admin/service-connections/{service_key}/test` | Validate & Test Platform Service Connection Readiness |
| GET | `/api/v1/integrations/audit-logs` | List Redacted Integration Audit Logs |
| GET | `/api/v1/integrations/calendar` | List Unified Multi-Platform Content Calendar (GBP, Meta, LinkedIn, X, YouTube) |
| GET | `/api/v1/integrations/connections` | List Organization Integration Connections |
| GET | `/api/v1/integrations/connections/{connection_id}` | Get Integration Connection Details |
| GET | `/api/v1/integrations/connections/{connection_id}/accounts` | List Discovered External Accounts |
| POST | `/api/v1/integrations/connections/{connection_id}/accounts/discover` | Refresh Discovered External Accounts |
| DELETE | `/api/v1/integrations/connections/{connection_id}/accounts/{account_id}/map` | Remove External Account Business/Branch Mapping |
| POST | `/api/v1/integrations/connections/{connection_id}/accounts/{account_id}/map` | Map External Account to SocionAI Business or Branch |
| POST | `/api/v1/integrations/connections/{connection_id}/disconnect` | Disconnect Integration & Revoke Credentials |
| POST | `/api/v1/integrations/connections/{connection_id}/health-check` | Run Connection Health Check |
| POST | `/api/v1/integrations/connections/{connection_id}/reconnect` | Reconnect or Refresh Integration Connection |
| GET | `/api/v1/integrations/connections/{connection_id}/status` | Get Integration Connection Status |
| POST | `/api/v1/integrations/connections/{connection_id}/sync` | Trigger Connection Synchronization Job |
| GET | `/api/v1/integrations/connections/{connection_id}/sync-history` | List Synchronization Job History |
| GET | `/api/v1/integrations/oauth/callback/{provider_id}` | Handle OAuth Callback & Establish Connection |
| POST | `/api/v1/integrations/oauth/callback/{provider_id}` | Complete OAuth Authorization With a Protected JSON Body |
| GET | `/api/v1/integrations/overview` | Centralized Organization Social Account & Integration Center Overview |
| GET | `/api/v1/integrations/providers` | List Integration Providers |
| POST | `/api/v1/integrations/providers/seed` | Seed Default 10-Provider Integration Catalogue (Platform Admin) |
| GET | `/api/v1/integrations/providers/{provider_id}` | Get Integration Provider Details |
| POST | `/api/v1/integrations/providers/{provider_id}/authorize` | Initiate OAuth 2.0 Authorization Flow |
| GET | `/api/v1/integrations/providers/{provider_id}/capabilities` | List Provider Capabilities |
| GET | `/api/v1/integrations/setup-readiness` | Customer Workspace Setup & Service Connections Readiness |
| POST | `/api/v1/integrations/vault/rotate-key` | Rotate Token Vault Encryption Key for Organization |
| GET | `/api/v1/integrations/webhooks/{provider_id}` | Provider Webhook Verification Handshake |
| POST | `/api/v1/integrations/webhooks/{provider_id}` | Ingest Verified Provider Webhook Event |
| GET | `/api/v1/integrations/webhooks/{provider_id}/events` | List Tenant Webhook Events |
| POST | `/api/v1/integrations/webhooks/{provider_id}/subscriptions` | Register Tenant Webhook Subscription |

### Google Ads API v26

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/google-ads/accounts` | List Connected Google Ads Customer & MCC Accounts |
| POST | `/api/v1/integrations/google-ads/accounts/{account_db_id}/disconnect` | Disconnect Google Ads Account & Revoke OAuth Tokens |
| GET | `/api/v1/integrations/google-ads/accounts/{account_db_id}/health` | Check Google Ads Account Authorization, Access Tier & Suspension Status |
| GET | `/api/v1/integrations/google-ads/ad-groups` | List Ad Groups |
| POST | `/api/v1/integrations/google-ads/ad-groups` | Create Channel-Compatible Ad Group (or AssetGroup for PMax) |
| PATCH | `/api/v1/integrations/google-ads/ad-groups/{ad_group_db_id}` | Update or Pause/Resume Ad Group |
| GET | `/api/v1/integrations/google-ads/ads` | List Ads & Policy Review Statuses |
| POST | `/api/v1/integrations/google-ads/ads` | Create Validated Responsive Search / Display / Video Ad (Enters PENDING_REVIEW) |
| GET | `/api/v1/integrations/google-ads/budgets` | List Configured Google Ads Budgets (Micros & Currency) |
| POST | `/api/v1/integrations/google-ads/budgets` | Create Google Ads Micros Campaign Budget (Spend Confirmation Required) |
| PATCH | `/api/v1/integrations/google-ads/budgets/{budget_db_id}` | Update Campaign Budget (Explicit Confirmation Required on Increases) |
| GET | `/api/v1/integrations/google-ads/campaigns` | List Google Ads Campaigns |
| POST | `/api/v1/integrations/google-ads/campaigns` | Create Google Ads Campaign (Defaults PAUSED; Requires Spend Confirmation to Activate) |
| PATCH | `/api/v1/integrations/google-ads/campaigns/{campaign_db_id}` | Update Google Ads Campaign Settings, Bidding or Budget |
| POST | `/api/v1/integrations/google-ads/campaigns/{campaign_db_id}/activate` | Activate Campaign (Requires Budgets Approve Role & confirm_spend_action=true) |
| POST | `/api/v1/integrations/google-ads/campaigns/{campaign_db_id}/approve` | Record SocionAI Campaign Budget Approval (Stays PAUSED Until Spend-Confirmed Activation) |
| POST | `/api/v1/integrations/google-ads/campaigns/{campaign_db_id}/pause` | Pause Active Google Ads Campaign |
| GET | `/api/v1/integrations/google-ads/capabilities` | List Verified Supported & Unsupported Google Ads Capabilities |
| GET | `/api/v1/integrations/google-ads/conversions` | List Discovered Read-Only Google Ads Conversion Actions |
| POST | `/api/v1/integrations/google-ads/conversions/sync` | Discover Read-Only Conversion Actions via GAQL |
| POST | `/api/v1/integrations/google-ads/discover` | Discover Accessible Customer & MCC Accounts via listAccessibleCustomers + GAQL |
| GET | `/api/v1/integrations/google-ads/keywords` | List Keywords & Negative Keywords |
| POST | `/api/v1/integrations/google-ads/keywords` | Add Search Keyword (EXACT/PHRASE/BROAD) or Negative Keyword |
| PATCH | `/api/v1/integrations/google-ads/keywords/{keyword_db_id}` | Pause, Enable, Remove or Update Keyword Match Type |
| GET | `/api/v1/integrations/google-ads/mappings` | List Google Ads Account <-> Business Mappings |
| POST | `/api/v1/integrations/google-ads/mappings` | Map Google Ads Customer Account to SocionAI Business & Branch |
| POST | `/api/v1/integrations/google-ads/oauth/authorize` | Initiate Google Ads OAuth 2.0 PKCE Handshake (adwords scope) |
| POST | `/api/v1/integrations/google-ads/oauth/callback` | Complete Google Ads OAuth Callback & Discover Customer / MCC Hierarchy |
| POST | `/api/v1/integrations/google-ads/reports/query` | Execute Single-Currency GoogleAdsService GAQL Report with Period Comparison |
| GET | `/api/v1/integrations/google-ads/reports/summary` | Currency-Grouped Cross-Campaign Spend & ROAS Summary |
| GET | `/api/v1/integrations/google-ads/status` | Get Google Ads API v26 Connection & Project Access Tier Status |
| GET | `/api/v1/integrations/google-ads/sync/checkpoints` | List Google Ads Incremental Sync Checkpoints & Quota Consumption |
| POST | `/api/v1/integrations/google-ads/unsupported-actions` | Explicitly Reject Unsupported Google Ads Operations (HTTP 422) |

### Google Analytics 4 (GA4) Integration

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/google-analytics/accounts` | List Discovered GA4 Accounts |
| GET | `/api/v1/integrations/google-analytics/capabilities` | List Verified Supported & Unsupported GA4 Capabilities |
| GET | `/api/v1/integrations/google-analytics/cross-platform-summary` | Cross-Platform SocionAI Normalized Analytics Summary (All 10 Providers) |
| POST | `/api/v1/integrations/google-analytics/discover` | Refresh GA4 Account & Property Discovery via Admin API v1beta |
| GET | `/api/v1/integrations/google-analytics/exports/csv` | Export Stored GA4 Metric Records as CSV (Formula-Injection Safe) |
| GET | `/api/v1/integrations/google-analytics/freshness` | Get GA4 Freshness, Thresholding & Quota Status |
| GET | `/api/v1/integrations/google-analytics/mappings` | List GA4 Business & Branch Mappings |
| POST | `/api/v1/integrations/google-analytics/mappings` | Map GA4 Property to SocionAI Business, Branch, Website or App |
| POST | `/api/v1/integrations/google-analytics/oauth/authorize` | Initiate Google Analytics 4 OAuth 2.0 PKCE Handshake |
| POST | `/api/v1/integrations/google-analytics/oauth/callback` | Complete GA4 OAuth Callback & Discover Accounts, Properties & Data Streams |
| GET | `/api/v1/integrations/google-analytics/properties` | List Connected GA4 Properties |
| GET | `/api/v1/integrations/google-analytics/properties/{property_db_id}` | Get GA4 Property Details, Data Streams & Admin Metadata |
| GET | `/api/v1/integrations/google-analytics/properties/{property_db_id}/admin-metadata` | Read-Only Admin API v1beta Metadata (Custom Dimensions/Metrics, Key Events, Ads Links) |
| POST | `/api/v1/integrations/google-analytics/properties/{property_db_id}/admin-mutate` | Guarded Admin Configuration Mutation Gate (Requires analytics.edit + Confirmation) |
| POST | `/api/v1/integrations/google-analytics/properties/{property_db_id}/disconnect` | Disconnect GA4 Property Mapping & Sync |
| GET | `/api/v1/integrations/google-analytics/properties/{property_db_id}/streams` | List Discovered Web & App Data Streams for GA4 Property |
| POST | `/api/v1/integrations/google-analytics/properties/{property_db_id}/sync` | Synchronize GA4 Historical Metrics & Freshness Checkpoint |
| GET | `/api/v1/integrations/google-analytics/records` | List Persisted Normalized GA4 Metric Records |
| POST | `/api/v1/integrations/google-analytics/reports/acquisition` | Run GA4 Traffic & User Acquisition Report |
| POST | `/api/v1/integrations/google-analytics/reports/conversions` | Run GA4 Key Events & Conversion Performance Report |
| POST | `/api/v1/integrations/google-analytics/reports/custom/execute` | Execute Compatibility-Verified Custom GA4 Report |
| POST | `/api/v1/integrations/google-analytics/reports/custom/validate` | Validate GA4 Custom Dimensions & Metrics via checkCompatibility |
| GET | `/api/v1/integrations/google-analytics/reports/definitions` | List Saved GA4 Report Definitions |
| POST | `/api/v1/integrations/google-analytics/reports/definitions` | Save Reusable GA4 Custom Report Definition |
| POST | `/api/v1/integrations/google-analytics/reports/ecommerce` | Run Conditional GA4 E-Commerce Product & Funnel Report |
| POST | `/api/v1/integrations/google-analytics/reports/engagement` | Run GA4 Engagement & User Behavior Report |
| GET | `/api/v1/integrations/google-analytics/reports/google-ads-attribution` | Cross-Provider Linked Google Ads + GA4 Paid Traffic Comparison (No Double-Counting) |
| POST | `/api/v1/integrations/google-analytics/reports/realtime` | Run GA4 Realtime Data API Report (Trailing 30m Only) |
| POST | `/api/v1/integrations/google-analytics/reports/standard` | Run Standard GA4 Historical Overview Report |
| GET | `/api/v1/integrations/google-analytics/status` | Get Google Analytics 4 Integration Status, Freshness & Quotas |

### Google Business Profile (GBP)

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/google-business-profile/accounts` | List Discovered Google Business Accounts |
| POST | `/api/v1/integrations/google-business-profile/accounts/discover` | Discover Google Business Accounts & Locations from Google API / Sandbox |
| GET | `/api/v1/integrations/google-business-profile/capabilities` | List Verified GBP API Capabilities & Unsupported Limitations |
| GET | `/api/v1/integrations/google-business-profile/locations` | List Discovered Google Business Locations |
| POST | `/api/v1/integrations/google-business-profile/locations/discover` | Discover & Refresh GBP Locations for Connection |
| GET | `/api/v1/integrations/google-business-profile/locations/{gbp_location_id}/diff` | Inspect Field-Level Diff & Conflicts Between SocionAI and Google Location |
| DELETE | `/api/v1/integrations/google-business-profile/locations/{gbp_location_id}/map` | Remove GBP Location to SocionAI Business/Branch Mapping |
| POST | `/api/v1/integrations/google-business-profile/locations/{gbp_location_id}/map` | Map GBP Location to SocionAI Business & Optional Branch |
| POST | `/api/v1/integrations/google-business-profile/locations/{gbp_location_id}/sync-info` | Synchronize Business Information Between SocionAI and Google (Selective Fields) |
| GET | `/api/v1/integrations/google-business-profile/media` | List GBP Location Media Items |
| POST | `/api/v1/integrations/google-business-profile/media` | Attach Photo/Media to Verified GBP Location |
| POST | `/api/v1/integrations/google-business-profile/notifications/configure` | Configure Google Cloud Pub/Sub Notification Settings for GBP Account |
| GET | `/api/v1/integrations/google-business-profile/posts` | List GBP Local Posts (Draft, Scheduled, Published, Failed) |
| POST | `/api/v1/integrations/google-business-profile/posts` | Create, Schedule, or Publish GBP Local Post |
| POST | `/api/v1/integrations/google-business-profile/posts/sync` | Synchronize Existing Local Posts from Google Business Profile |
| DELETE | `/api/v1/integrations/google-business-profile/posts/{post_id}` | Delete Draft, Scheduled, or Remote Published GBP Local Post |
| PATCH | `/api/v1/integrations/google-business-profile/posts/{post_id}` | Update Draft, Scheduled, or Published GBP Local Post |
| POST | `/api/v1/integrations/google-business-profile/posts/{post_id}/publish-now` | Publish Draft or Scheduled GBP Local Post Immediately |
| GET | `/api/v1/integrations/google-business-profile/reviews` | List Synchronized GBP Customer Reviews |
| POST | `/api/v1/integrations/google-business-profile/reviews/sync` | Synchronize Customer Reviews for GBP Location(s) |
| DELETE | `/api/v1/integrations/google-business-profile/reviews/{review_id}` | Unsupported: Google Does Not Allow Deleting Customer Reviews |
| DELETE | `/api/v1/integrations/google-business-profile/reviews/{review_id}/reply` | Delete Owner Reply from Customer Review |
| PUT | `/api/v1/integrations/google-business-profile/reviews/{review_id}/reply` | Create or Update Owner Reply to Customer Review |
| GET | `/api/v1/integrations/google-business-profile/status` | Get Google Business Profile Integration Status & Summary |
| GET | `/api/v1/integrations/google-business-profile/sync-logs` | List GBP Synchronization & Conflict Logs |

### Health

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/health` | Aggregate System Health |
| GET | `/api/v1/health/live` | Liveness Probe |
| GET | `/api/v1/health/ready` | Readiness Probe |
| GET | `/api/v1/health/storage` | S3 Object Storage Health Probe |
| GET | `/health` | Aggregate System Health |
| GET | `/health/live` | Liveness Probe |
| GET | `/health/ready` | Readiness Probe |
| GET | `/health/storage` | S3 Object Storage Health Probe |

### Identity & Authentication

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/auth/apple/verify` | Sign In with Apple Identity Token |
| POST | `/api/v1/auth/bootstrap-admin` | Bootstrap Initial Platform Administrator |
| GET | `/api/v1/auth/captcha/audio/{token}` | Get Spoken Formant WAV Audio for CAPTCHA Token |
| POST | `/api/v1/auth/captcha/challenge` | Issue Signed CAPTCHA Challenge |
| POST | `/api/v1/auth/captcha/verify` | Verify Signed CAPTCHA Challenge |
| POST | `/api/v1/auth/change-password` | Change Password with Policy & History Enforcement |
| GET | `/api/v1/auth/email-logs` | Get My Email Delivery Logs |
| POST | `/api/v1/auth/login` | Authenticate User Credentials |
| POST | `/api/v1/auth/logout` | Logout Active Session |
| GET | `/api/v1/auth/me` | Get Current User Profile & Organizations |
| POST | `/api/v1/auth/mfa/disable` | Disable TOTP MFA |
| POST | `/api/v1/auth/mfa/enroll` | Enroll TOTP MFA and Generate Recovery Codes |
| GET | `/api/v1/auth/mfa/status` | Get Current User MFA Status |
| POST | `/api/v1/auth/mfa/verify` | Verify TOTP Code and Activate MFA |
| GET | `/api/v1/auth/password-policy` | Get Effective Password Policy |
| PUT | `/api/v1/auth/password-policy` | Update Organization Password Policy |
| POST | `/api/v1/auth/password-reset/confirm` | Confirm Password Reset |
| POST | `/api/v1/auth/password-reset/request` | Request Password Reset |
| POST | `/api/v1/auth/refresh` | Refresh Authentication Session |
| POST | `/api/v1/auth/register` | Register New User Account |
| POST | `/api/v1/auth/role-simulator` | Simulate Effective RBAC Permissions for a Role (Platform Admin) |
| GET | `/api/v1/auth/session` | Check Cookie Session State Without 401 Noise |
| GET | `/api/v1/auth/sessions` | List Active and Recent User Sessions |
| POST | `/api/v1/auth/sessions/revoke-all` | Revoke All Active Sessions for Current User |
| DELETE | `/api/v1/auth/sessions/{session_id}` | Revoke a Specific User Session |
| POST | `/api/v1/auth/verify-email/confirm` | Confirm Verification Otp |
| POST | `/api/v1/auth/verify-email/send` | Send Verification Otp |

### Integrations - TikTok

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/tiktok/accounts` | List Accounts |
| GET | `/api/v1/integrations/tiktok/mappings` | List Mappings |
| POST | `/api/v1/integrations/tiktok/mappings` | Create Mapping |
| GET | `/api/v1/integrations/tiktok/videos` | List Videos |
| POST | `/api/v1/integrations/tiktok/videos` | Publish Video |
| POST | `/api/v1/integrations/tiktok/videos/{video_id}/cancel` | Cancel Video |

### LinkedIn Professional & Organization

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/linkedin/analytics/snapshots` | List LinkedIn Analytics Snapshots |
| POST | `/api/v1/integrations/linkedin/analytics/sync` | Sync LinkedIn Organization Share, Follower, Page & Scoped Member Analytics |
| GET | `/api/v1/integrations/linkedin/capabilities` | List Verified LinkedIn Capabilities & Policy Restrictions |
| GET | `/api/v1/integrations/linkedin/comments` | List Synced LinkedIn Comments |
| POST | `/api/v1/integrations/linkedin/comments/sync` | Sync LinkedIn Organization Post Comments & Social Reactions |
| DELETE | `/api/v1/integrations/linkedin/comments/{comment_id}` | Delete a LinkedIn Organization Comment |
| POST | `/api/v1/integrations/linkedin/comments/{comment_id}/reply` | Reply to a LinkedIn Comment (Manual Operator Moderation Only) |
| POST | `/api/v1/integrations/linkedin/discover` | Discover LinkedIn Member Identity (/v2/userinfo) & Administered Organizations |
| GET | `/api/v1/integrations/linkedin/mappings` | List LinkedIn-to-Business Mappings |
| POST | `/api/v1/integrations/linkedin/mappings` | Map LinkedIn Organization or Member Profile to SocionAI Business / Branch |
| DELETE | `/api/v1/integrations/linkedin/mappings/{mapping_id}` | Deactivate LinkedIn Business/Branch Mapping |
| POST | `/api/v1/integrations/linkedin/media/presign-upload` | Issue S3 Pre-Signed URL for LinkedIn Image, Video, or Document Upload |
| GET | `/api/v1/integrations/linkedin/members` | List Discovered LinkedIn Member Identities |
| POST | `/api/v1/integrations/linkedin/oauth/authorize` | Initiate LinkedIn OAuth 2.0 Authorization (Community Management or OIDC Share) |
| POST | `/api/v1/integrations/linkedin/oauth/callback` | Complete LinkedIn OAuth Callback & Initial Member/Organization Discovery |
| GET | `/api/v1/integrations/linkedin/organizations` | List Discovered LinkedIn Company Organization Pages |
| GET | `/api/v1/integrations/linkedin/posts` | List LinkedIn Posts & Scheduled Queue |
| POST | `/api/v1/integrations/linkedin/posts` | Create LinkedIn Post (Text, Article, Single/Multi-Image, Video, Document, Poll) |
| DELETE | `/api/v1/integrations/linkedin/posts/{post_id}` | Delete Published or Cancel Scheduled LinkedIn Post |
| PATCH | `/api/v1/integrations/linkedin/posts/{post_id}` | Update Draft or Scheduled LinkedIn Post |
| POST | `/api/v1/integrations/linkedin/posts/{post_id}/publish` | Publish Approved/Draft LinkedIn Post Immediately (/rest/posts) |
| POST | `/api/v1/integrations/linkedin/posts/{post_id}/schedule` | Schedule LinkedIn Post in SocionAI Celery Scheduler |
| GET | `/api/v1/integrations/linkedin/status` | Get LinkedIn Integration Status & Summary |
| POST | `/api/v1/integrations/linkedin/sync` | Trigger Consolidated LinkedIn Sync (Assets, Comments, Analytics) |
| GET | `/api/v1/integrations/linkedin/sync-logs` | List LinkedIn Sync & Quota Telemetry Logs |
| GET | `/api/v1/integrations/linkedin/webhooks` | LinkedIn Webhook URL Ownership Validation (challengeCode HMAC-SHA256) |
| POST | `/api/v1/integrations/linkedin/webhooks` | Ingest Verified LinkedIn Organization Social Action Notification Webhook |

### Marketing Automation

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/automations/admin/overview` | Admin Overview |
| POST | `/api/v1/automations/agent/control` | Control Agent Run |
| POST | `/api/v1/automations/agent/mode` | Update Agent Mode |
| GET | `/api/v1/automations/agent/state` | Get Agent State |
| GET | `/api/v1/automations/capabilities` | Capabilities |
| GET | `/api/v1/automations/dashboard` | Dashboard |
| GET | `/api/v1/automations/lead-gen/apify-status` | Get Lead Gen Apify Status |
| PUT | `/api/v1/automations/lead-gen/apify-token` | Update Lead Gen Apify Token |
| POST | `/api/v1/automations/lead-gen/approve-send` | Approve And Send Lead Gen Outreach |
| POST | `/api/v1/automations/lead-gen/run` | Run Lead Generation Agent |
| POST | `/api/v1/automations/presets/asmr-youtube-shorts` | Create Asmr Youtube Shorts Preset |
| POST | `/api/v1/automations/presets/landing-page-cro` | Create Landing Page Cro Preset |
| POST | `/api/v1/automations/presets/lead-generation-agent` | Create Lead Generation Agent Preset |
| POST | `/api/v1/automations/presets/linkedin-autopilot` | Create Linkedin Autopilot Preset |
| POST | `/api/v1/automations/presets/process-improvement` | Create Process Improvement Preset |
| GET | `/api/v1/automations/runs` | List Runs |
| GET | `/api/v1/automations/runs/{run_id}` | Get Run |
| POST | `/api/v1/automations/runs/{run_id}/control` | Control Run |
| GET | `/api/v1/automations/sop/baserow` | Get Sop Baserow |
| PUT | `/api/v1/automations/sop/baserow` | Upsert Sop Baserow |
| GET | `/api/v1/automations/sop/feedback` | List Sop Feedback |
| POST | `/api/v1/automations/sop/feedback` | Submit Sop Feedback |
| GET | `/api/v1/automations/sop/procedures` | List Sop Procedures |
| POST | `/api/v1/automations/sop/procedures` | Create Sop Procedure |
| GET | `/api/v1/automations/sop/suggestions` | List Sop Suggestions |
| POST | `/api/v1/automations/sop/suggestions/{suggestion_id}/review` | Review Sop Suggestion |
| POST | `/api/v1/automations/validate` | Validate |
| POST | `/api/v1/automations/viral-videos/run` | Run Viral Video Pipeline Endpoint |
| GET | `/api/v1/automations/viral-videos/runs` | List Viral Video Runs Endpoint |
| GET | `/api/v1/automations/viral-videos/runs/{run_id}` | Get Viral Video Run Endpoint |
| GET | `/api/v1/automations/workflows` | List Workflows |
| POST | `/api/v1/automations/workflows` | Create Workflow |
| GET | `/api/v1/automations/workflows/{workflow_id}` | Get Workflow |
| PUT | `/api/v1/automations/workflows/{workflow_id}` | Update Workflow |
| POST | `/api/v1/automations/workflows/{workflow_id}/lifecycle` | Lifecycle |
| POST | `/api/v1/automations/workflows/{workflow_id}/runs` | Create Run |

### Meta (Facebook Pages & Instagram Professional)

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/meta/capabilities` | List Verified Meta Facebook & Instagram Capabilities & Limitations |
| GET | `/api/v1/integrations/meta/comments` | List Synchronized Meta Comments |
| POST | `/api/v1/integrations/meta/comments/sync` | Synchronize Facebook & Instagram Comments |
| DELETE | `/api/v1/integrations/meta/comments/{comment_id}` | Delete a Meta Comment Where Supported |
| POST | `/api/v1/integrations/meta/comments/{comment_id}/hide` | Hide a Meta Comment |
| POST | `/api/v1/integrations/meta/comments/{comment_id}/reply` | Manually Reply to a Meta Comment (No AI Auto-Reply) |
| POST | `/api/v1/integrations/meta/comments/{comment_id}/unhide` | Unhide a Meta Comment |
| POST | `/api/v1/integrations/meta/data-deletion` | Meta Platform User Data Deletion Callback |
| GET | `/api/v1/integrations/meta/data-deletion/{confirmation_code}` | Check Meta Data Deletion Request Status |
| POST | `/api/v1/integrations/meta/discover` | Discover Managed Facebook Pages & Eligible Instagram Professional Accounts |
| GET | `/api/v1/integrations/meta/facebook/pages` | List Discovered Facebook Pages |
| GET | `/api/v1/integrations/meta/insights` | List Meta Insight Snapshots |
| POST | `/api/v1/integrations/meta/insights/sync` | Synchronize Verified Meta Page & Instagram Insights ('views', 'reach', 'page_follows') |
| GET | `/api/v1/integrations/meta/instagram/accounts` | List Discovered Instagram Professional Accounts (Business & Creator) |
| GET | `/api/v1/integrations/meta/mappings` | List Meta-to-Business Mappings |
| POST | `/api/v1/integrations/meta/mappings` | Map Meta Page or IG Account to SocionAI Business / Branch |
| DELETE | `/api/v1/integrations/meta/mappings/{mapping_id}` | Deactivate Meta Business/Branch Mapping |
| POST | `/api/v1/integrations/meta/oauth/authorize` | Initiate Meta OAuth 2.0 Authorization (Facebook Login or IG Professional Login) |
| POST | `/api/v1/integrations/meta/oauth/callback` | Complete Meta OAuth Callback, Long-Lived Exchange & Initial Page/IG Sync |
| GET | `/api/v1/integrations/meta/posts` | List Meta Social Posts |
| POST | `/api/v1/integrations/meta/posts` | Create Single or Cross-Platform Meta Social Post (Draft, Schedule, or Publish) |
| GET | `/api/v1/integrations/meta/posts/{post_id}` | Get Meta Social Post Details |
| PATCH | `/api/v1/integrations/meta/posts/{post_id}` | Update Unpublished Meta Post (Blocks IG Post-Publish Caption Edits) |
| POST | `/api/v1/integrations/meta/posts/{post_id}/approve` | Approve Meta Social Post |
| POST | `/api/v1/integrations/meta/posts/{post_id}/cancel` | Cancel Draft, Pending, or Scheduled Meta Social Post |
| POST | `/api/v1/integrations/meta/posts/{post_id}/publish` | Publish Meta Social Post Immediately Across Target Destinations |
| POST | `/api/v1/integrations/meta/posts/{post_id}/retry` | Retry Failed Targets of a Meta Social Post |
| POST | `/api/v1/integrations/meta/posts/{post_id}/schedule` | Schedule Meta Social Post for Future Publication |
| GET | `/api/v1/integrations/meta/status` | Get Meta Integration Status & Summary |
| GET | `/api/v1/integrations/meta/sync-logs` | List Meta Sync & Webhook Processing Logs |
| GET | `/api/v1/integrations/meta/webhooks` | Meta Webhook Subscription Verification Handshake (hub.challenge) |
| POST | `/api/v1/integrations/meta/webhooks` | Ingest Verified Meta Page/Instagram Webhook (X-Hub-Signature-256) |

### Multi-Tenant Organizations

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/admin/organizations` | List All Platform Organizations (Admin) |
| POST | `/api/v1/agencies` | Register Agency Profile |
| POST | `/api/v1/agencies/{agency_org_id}/access-requests` | Agency Requests Client Access |
| GET | `/api/v1/agencies/{agency_org_id}/clients` | Agency Lists Client Organizations |
| POST | `/api/v1/agencies/{agency_org_id}/clients/{relationship_id}/employees` | Assign Agency Employee to Client Org |
| GET | `/api/v1/invitations/me` | List Pending Invitations for Current User |
| POST | `/api/v1/invitations/{token}/accept` | Accept Organization Invitation |
| POST | `/api/v1/invitations/{token}/reject` | Reject Organization Invitation |
| GET | `/api/v1/organizations` | List Accessible Organizations |
| POST | `/api/v1/organizations` | Create Organization |
| DELETE | `/api/v1/organizations/{organization_id}` | Soft Delete Organization |
| GET | `/api/v1/organizations/{organization_id}` | Get Organization Details |
| PATCH | `/api/v1/organizations/{organization_id}` | Update Organization Details |
| DELETE | `/api/v1/organizations/{organization_id}/agencies/{agency_org_id}` | Client Revokes Agency Relationship |
| GET | `/api/v1/organizations/{organization_id}/agency-requests` | List Organization Agency Access Requests |
| POST | `/api/v1/organizations/{organization_id}/agency-requests/{request_id}/approve` | Client Approves Agency Access |
| POST | `/api/v1/organizations/{organization_id}/agency-requests/{request_id}/reject` | Client Rejects Agency Access |
| GET | `/api/v1/organizations/{organization_id}/audit-logs` | List Organization Audit Logs |
| GET | `/api/v1/organizations/{organization_id}/invitations` | List Pending Invitations |
| POST | `/api/v1/organizations/{organization_id}/invitations` | Invite User to Organization |
| POST | `/api/v1/organizations/{organization_id}/invitations/{invite_id}/revoke` | Revoke Pending Invitation |
| GET | `/api/v1/organizations/{organization_id}/members` | List Organization Members |
| DELETE | `/api/v1/organizations/{organization_id}/members/{user_id}` | Remove Organization Member |
| PATCH | `/api/v1/organizations/{organization_id}/members/{user_id}` | Update Member Role |
| POST | `/api/v1/organizations/{organization_id}/reinstate` | Reinstate Organization |
| POST | `/api/v1/organizations/{organization_id}/suspend` | Suspend Organization |
| GET | `/api/v1/organizations/{organization_id}/teams` | List Organization Teams |
| POST | `/api/v1/organizations/{organization_id}/teams` | Create Team / Department |
| POST | `/api/v1/organizations/{organization_id}/teams/{team_id}/members` | Assign Team Member |
| DELETE | `/api/v1/organizations/{organization_id}/teams/{team_id}/members/{user_id}` | Remove Team Member |
| POST | `/api/v1/organizations/{organization_id}/transfer-ownership` | Transfer Organization Ownership |

### Pinterest

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/pinterest/accounts` | List Connected Pinterest Accounts |
| DELETE | `/api/v1/integrations/pinterest/accounts/{account_db_id}` | Disconnect Pinterest Account & Revoke OAuth Token |
| GET | `/api/v1/integrations/pinterest/accounts/{account_db_id}` | Get Pinterest Account Detail |
| POST | `/api/v1/integrations/pinterest/accounts/{account_db_id}/disconnect` | Disconnect Pinterest Account & Revoke OAuth Token |
| GET | `/api/v1/integrations/pinterest/accounts/{account_db_id}/health` | Verify Pinterest Account Token & Scope Health |
| GET | `/api/v1/integrations/pinterest/analytics` | List Cached Pinterest Analytics Records |
| POST | `/api/v1/integrations/pinterest/analytics` | Query Pinterest Analytics (Account, Pin, or Derived Board Rollup scope) |
| GET | `/api/v1/integrations/pinterest/boards` | List Pinterest Boards (cached from last sync) |
| POST | `/api/v1/integrations/pinterest/boards` | Create a New Pinterest Board |
| POST | `/api/v1/integrations/pinterest/boards/sync` | Sync Pinterest Boards from API for Connected Account |
| GET | `/api/v1/integrations/pinterest/boards/{board_db_id}` | Get Pinterest Board Detail |
| PATCH | `/api/v1/integrations/pinterest/boards/{board_db_id}` | Update Pinterest Board Metadata |
| GET | `/api/v1/integrations/pinterest/boards/{board_db_id}/pins` | List Remote & Local Pins Belonging to a Pinterest Board |
| GET | `/api/v1/integrations/pinterest/capabilities` | List Verified Pinterest API v5 Capabilities |
| POST | `/api/v1/integrations/pinterest/discover` | Discover Pinterest Accounts via Connected OAuth Token |
| GET | `/api/v1/integrations/pinterest/mappings` | List Pinterest Account-to-Business Mappings |
| POST | `/api/v1/integrations/pinterest/mappings` | Map Pinterest Account to SocionAI Business / Branch |
| DELETE | `/api/v1/integrations/pinterest/mappings/{mapping_id}` | Remove Pinterest Account-to-Business Mapping |
| GET | `/api/v1/integrations/pinterest/media` | List Staged Pinterest Media Uploads (Internal s3_key redacted) |
| POST | `/api/v1/integrations/pinterest/media/presign` | Step 1: Request Pinterest Media Upload Presign URL (Image or Video) |
| GET | `/api/v1/integrations/pinterest/media/{media_upload_id}` | Get Pinterest Media Upload Status & Processing Details |
| POST | `/api/v1/integrations/pinterest/media/{media_upload_id}/complete` | Step 3: Complete Pinterest Media Upload & Trigger Video Registration (Video only) |
| POST | `/api/v1/integrations/pinterest/oauth/authorize` | Initiate Pinterest OAuth 2.0 Authorization (Authorization Code + PKCE) |
| POST | `/api/v1/integrations/pinterest/oauth/callback` | Complete Pinterest OAuth Callback & Auto-Discover Account |
| GET | `/api/v1/integrations/pinterest/pins` | List Pinterest Pins with Lifecycle Status Filter |
| POST | `/api/v1/integrations/pinterest/pins` | Create a New Pinterest Pin (DRAFT, SCHEDULED, APPROVAL, or immediate publish) |
| DELETE | `/api/v1/integrations/pinterest/pins/{pin_db_id}` | Delete Pinterest Pin (requires confirm=true for published pins) |
| GET | `/api/v1/integrations/pinterest/pins/{pin_db_id}` | Get Pinterest Pin Detail |
| PATCH | `/api/v1/integrations/pinterest/pins/{pin_db_id}` | Update Pinterest Pin Metadata (title, description, link, alt_text) |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/approve` | Approve Pinterest Pin (PENDING_APPROVAL → APPROVED / SCHEDULED) |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/cancel` | Cancel Scheduled/Draft Pinterest Pin (→ CANCELLED) |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/publish-now` | Publish Pinterest Pin Immediately |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/retry` | Retry Failed Pinterest Pin Publication |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/schedule` | Schedule Pinterest Pin for Future Worker Publishing |
| POST | `/api/v1/integrations/pinterest/pins/{pin_db_id}/submit` | Submit Pinterest Pin for Approval (DRAFT → PENDING_APPROVAL) |
| GET | `/api/v1/integrations/pinterest/status` | Get Pinterest Integration Status & Access Tier Summary |
| POST | `/api/v1/integrations/pinterest/sync` | Trigger Manual Pinterest Data Synchronization |
| GET | `/api/v1/integrations/pinterest/sync/logs` | List Pinterest Synchronization Audit Logs |
| POST | `/api/v1/integrations/pinterest/unsupported/{operation}` | Explicit guard for Pinterest API v5 unsupported operations |

### Platform Admin BI

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/admin/bi` | Get Platform Admin Bi Dashboard |

### Platform Control Center & Release Governance

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/platform/admin/control-center` | Enterprise Admin Control Center Overview (Overview, Health & Activity) |
| GET | `/api/v1/platform/admin/overview` | Platform Admin Unified Overview Dashboard |
| GET | `/api/v1/platform/admin/role-simulator` | Simulate Role Permissions Endpoint |
| GET | `/api/v1/platform/admin/support-tickets` | List Support Tickets Across Platform (Support Admin) |
| GET | `/api/v1/platform/admin/support-tickets/{organization_id}/{ticket_id}` | Get Support Ticket Detail Including Internal Notes (Support Admin) |
| PATCH | `/api/v1/platform/admin/support-tickets/{organization_id}/{ticket_id}` | Update Support Ticket Triage Status (Support Admin) |
| POST | `/api/v1/platform/admin/support-tickets/{organization_id}/{ticket_id}/comments` | Add Support Admin Reply or Internal Note |
| GET | `/api/v1/platform/admin/users` | List Platform Users & Role Governance Directory (Admin) |
| PATCH | `/api/v1/platform/admin/users/{user_id}/platform-role` | Update Platform Administrator Role (Super Admin) |
| GET | `/api/v1/platform/audit-center` | Consolidated Tamper-Resistant Audit & Governance Center |
| GET | `/api/v1/platform/audit-logs` | List Immutable Platform Operations & Release Audit Logs |
| GET | `/api/v1/platform/backups` | List Verified PostgreSQL Backup Records |
| POST | `/api/v1/platform/backups` | Record Pre-Deploy / Manual Backup Snapshot |
| POST | `/api/v1/platform/backups/{backup_id}/validate` | Validate Backup Checksum, Size & Artifact Existence |
| PUT | `/api/v1/platform/banner` | Configure Dynamic Top Banner (Environment / Notification / Coupon) |
| GET | `/api/v1/platform/compliance/exports` | List Compliance Exports Endpoint |
| POST | `/api/v1/platform/compliance/exports` | Create Compliance Export Endpoint |
| GET | `/api/v1/platform/compliance/retention` | List Retention Policies Endpoint |
| POST | `/api/v1/platform/compliance/retention` | Create Retention Policy Endpoint |
| GET | `/api/v1/platform/configs` | List Runtime Operational Configurations |
| PUT | `/api/v1/platform/configs` | Upsert Runtime Operational Configuration (Rejects Secrets) |
| GET | `/api/v1/platform/dashboard/agency` | Agency Portfolio Dashboard Summary |
| GET | `/api/v1/platform/dashboard/customer` | Customer Operational Dashboard Summary |
| GET | `/api/v1/platform/deployments` | List Deployment & Rollback Execution History |
| POST | `/api/v1/platform/deployments` | Execute Approval-Gated Deployment or Workflow Dispatch |
| GET | `/api/v1/platform/developer/api-keys` | List Api Keys Endpoint |
| POST | `/api/v1/platform/developer/api-keys` | Create Api Key Endpoint |
| DELETE | `/api/v1/platform/developer/api-keys/{key_id}` | Revoke Api Key Endpoint |
| GET | `/api/v1/platform/developer/webhooks` | List Webhooks Endpoint |
| POST | `/api/v1/platform/developer/webhooks` | Create Webhook Endpoint |
| GET | `/api/v1/platform/dr/readiness` | Disaster Recovery Readiness, RPO/RTO Targets & Restore Ledger |
| POST | `/api/v1/platform/dr/restore-requests` | Submit Guarded Restore Readiness Request (Never Overwrites PROD Unverified) |
| GET | `/api/v1/platform/environment` | Get Active Non-Secret Environment & Release Banner Metadata |
| GET | `/api/v1/platform/environments` | List DEV, QA & PROD Environment Configurations |
| PATCH | `/api/v1/platform/environments/{env_key}` | Update Non-Secret Environment Descriptor or Deployment Lock |
| GET | `/api/v1/platform/feature-flags` | List Environment Feature Flags |
| PUT | `/api/v1/platform/feature-flags` | Create or Update Feature Flag for Target Environment |
| GET | `/api/v1/platform/incidents` | List Operational Incidents |
| POST | `/api/v1/platform/incidents` | Create Incident (With Alert Deduplication) |
| GET | `/api/v1/platform/incidents/{incident_id}` | Get Incident Detail & Timeline |
| PATCH | `/api/v1/platform/incidents/{incident_id}` | Transition Incident Status, Assign, Add Comment or Post-Incident Report |
| GET | `/api/v1/platform/integrations/health` | Centralized Integration, AI Provider & Email Health Dashboard |
| GET | `/api/v1/platform/jobs` | List Background Job Executions & Beat Schedules |
| POST | `/api/v1/platform/jobs/{task_id}/{action}` | Retry Allowlisted Job or Safely Cancel Pending Job |
| GET | `/api/v1/platform/logs` | Search & Filter Centralized Redacted Operational Logs |
| POST | `/api/v1/platform/logs` | Record Sanitized Operational Log Entry |
| GET | `/api/v1/platform/logs/export` | Export Redacted Operational Logs CSV (Permission-Controlled) |
| GET | `/api/v1/platform/maintenance` | List Scheduled Maintenance Announcements |
| POST | `/api/v1/platform/maintenance` | Publish Scheduled Maintenance Announcement |
| GET | `/api/v1/platform/monitoring` | Get Live Infrastructure Probes, Celery Queue Depth & Alert Stream |
| GET | `/api/v1/platform/monitoring/alert-notifications` | List Alert Notification History |
| GET | `/api/v1/platform/monitoring/alert-rules` | List Operational Alert Rules |
| PUT | `/api/v1/platform/monitoring/alert-rules` | Create or Update Alert Rule & Escalation Policy |
| POST | `/api/v1/platform/monitoring/alerts` | Create Platform Monitoring Alert |
| POST | `/api/v1/platform/monitoring/alerts/{alert_id}/{action}` | Acknowledge or Resolve Monitoring Alert |
| GET | `/api/v1/platform/monitoring/apm` | Application Performance Monitoring (APM) Query |
| GET | `/api/v1/platform/monitoring/infrastructure` | Infrastructure & Resource Telemetry (Honest Availability) |
| GET | `/api/v1/platform/monitoring/services` | Service Health Probes Across Repository Services |
| GET | `/api/v1/platform/monitoring/services/history` | Service Availability & Health History |
| GET | `/api/v1/platform/promotions` | List Release Promotion Requests & Approvals |
| POST | `/api/v1/platform/promotions` | Submit DEV -> QA or QA -> PROD Release Promotion Request |
| POST | `/api/v1/platform/promotions/{request_id}/decision` | Approve or Reject Promotion Request (QA or PROD Gate) |
| POST | `/api/v1/platform/public/contact` | Submit Public Website Contact & Compliance Inquiry |
| GET | `/api/v1/platform/releases` | List Tracked Platform Releases |
| POST | `/api/v1/platform/releases` | Register Release Manifest & Persist Automated Impact Analysis |
| POST | `/api/v1/platform/releases/analyze-impact` | Run Automated Change Impact & Risk Analysis |
| GET | `/api/v1/platform/releases/compare` | Compare Two Platform Releases (Modules, Migrations & Files) |
| POST | `/api/v1/platform/rollbacks` | Execute Environment Rollback & Optional Backup Restoration |
| GET | `/api/v1/platform/search` | Tenant-Scoped Global Search (Businesses, Campaigns, CRM Leads) |
| GET | `/api/v1/platform/security/events` | List Security Operations Events |
| POST | `/api/v1/platform/security/events` | Record Security Event |
| POST | `/api/v1/platform/security/events/{event_id}/incident` | Escalate Security Event to Incident |
| POST | `/api/v1/platform/security/integrations/{organization_id}/{connection_id}/revoke` | Revoke Integration Connection (Security Admin) |
| GET | `/api/v1/platform/security/url-threats` | List URL Phishing & Threat Analysis Scans |
| POST | `/api/v1/platform/security/url-threats/analyze` | Analyze URL for Phishing, Malicious Redirects & Threat IOCs |
| POST | `/api/v1/platform/security/url-threats/webhook` | Inbound SOAR Webhook for Automated URL Phishing & Threat Triage |
| GET | `/api/v1/platform/security/url-threats/{scan_id}` | Get URL Threat Analysis Detail & IOCs |
| POST | `/api/v1/platform/security/url-threats/{scan_id}/escalate` | Escalate URL Threat Scan to SOC Incident |
| POST | `/api/v1/platform/security/users/{user_id}/disable` | Disable Compromised User Account |
| POST | `/api/v1/platform/security/users/{user_id}/force-password-reset` | Force Password Reset & Revoke Sessions |
| POST | `/api/v1/platform/security/users/{user_id}/revoke-sessions` | Revoke Active Sessions for Compromised User |
| GET | `/api/v1/platform/status` | Public Customer-Safe System Status & Maintenance Page |
| GET | `/api/v1/platform/support/sla-analytics` | Support SLA & Workload Analytics |
| GET | `/api/v1/platform/support/sla-policies` | List Support SLA Policies |
| PUT | `/api/v1/platform/support/sla-policies` | Create or Update Support SLA Policy |
| POST | `/api/v1/platform/telemetry/frontend-errors` | Ingest Sanitized Frontend Application Error Telemetry |
| GET | `/api/v1/platform/tests` | List Test Suite Catalog & Historical Executions |
| POST | `/api/v1/platform/tests/runs` | Record Test Suite Execution & Evidence Link |
| GET | `/api/v1/platform/usage-governance` | Platform Subscription, AI & Resource Governance Overview |
| GET | `/api/v1/platform/whitelabel` | Get Whitelabel Endpoint |
| PUT | `/api/v1/platform/whitelabel` | Upsert Whitelabel Endpoint |

### Pluggable Telephony & Softphone

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/telephony/calls` | List Call Logs |
| POST | `/api/v1/telephony/calls/initiate` | Initiate Call |
| POST | `/api/v1/telephony/calls/{call_id}/dispose` | Dispose Call |
| POST | `/api/v1/telephony/calls/{call_id}/transfer` | Transfer Call |
| GET | `/api/v1/telephony/did-routes` | List Did Routes |
| POST | `/api/v1/telephony/did-routes` | Create Did Route |
| GET | `/api/v1/telephony/live-status` | Get Live Status |
| PUT | `/api/v1/telephony/presence` | Update Agent Presence |

### Realtime

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/realtime/events` | Tenant-scoped SSE real-time event stream |

### SaaS Subscriptions & Billing

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/admin/coupons` | List Administrative Coupons |
| POST | `/api/v1/admin/coupons` | Create Administrative Coupon |
| GET | `/api/v1/admin/feature-catalogue` | List Feature Catalogue |
| POST | `/api/v1/admin/feature-catalogue` | Create Feature Catalogue Entry |
| GET | `/api/v1/admin/plans` | List All Subscription Plans (Admin) |
| POST | `/api/v1/admin/plans` | Create Subscription Plan |
| PATCH | `/api/v1/admin/plans/{plan_id}` | Update Subscription Plan |
| POST | `/api/v1/admin/subscriptions/{subscription_id}/overrides` | Create Administrative Entitlement Override |
| GET | `/api/v1/billing/profile` | Get Billing Profile |
| PATCH | `/api/v1/billing/profile` | Update Billing Profile |
| POST | `/api/v1/billing/webhooks/{provider}` | Payment Gateway Webhook Ingress |
| POST | `/api/v1/coupons/validate` | Validate Promotional Coupon |
| GET | `/api/v1/entitlements/check/{feature_key}` | Check Specific Feature Entitlement |
| GET | `/api/v1/invoices` | List Organization Invoices |
| GET | `/api/v1/invoices/{invoice_id}` | Get Invoice by ID |
| GET | `/api/v1/plans` | List Public Subscription Plans |
| GET | `/api/v1/plans/{code}` | Get Subscription Plan by Code |
| POST | `/api/v1/subscriptions/cancel` | Cancel Subscription |
| POST | `/api/v1/subscriptions/checkout` | Initiate Subscription Checkout |
| GET | `/api/v1/subscriptions/current` | Get Current Tenant Subscription |
| POST | `/api/v1/subscriptions/renew` | Renew Subscription |
| POST | `/api/v1/usage/confirm/{reservation_id}` | Confirm Quota Reservation (Phase 2 & 3) |
| POST | `/api/v1/usage/record` | Record Usage Consumption Event |
| POST | `/api/v1/usage/release/{reservation_id}` | Release Quota Reservation (Phase 4) |
| POST | `/api/v1/usage/reserve` | Reserve Usage Quota (Phase 1) |
| GET | `/api/v1/usage/summary` | Get Usage Summary |

### Tenant Support & Diagnostics

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/support/tickets` | List Organization Support & Diagnostic Tickets |
| POST | `/api/v1/support/tickets` | Submit Tenant Support & Diagnostic Ticket |
| GET | `/api/v1/support/tickets/search` | Paginated & Filtered Organization Support Tickets |
| GET | `/api/v1/support/tickets/{ticket_id}` | Get Organization Support Ticket Detail (Customer-Visible Comments Only) |
| POST | `/api/v1/support/tickets/{ticket_id}/attachments` | Register Support Ticket Attachment |
| POST | `/api/v1/support/tickets/{ticket_id}/comments` | Add Customer Reply to Organization Support Ticket |

### Unified Social Inbox & Engagement

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/inbox/audit-logs` | List Unified Inbox Audit Logs |
| GET | `/api/v1/inbox/audit-logs/export` | Export Unified Inbox Audit Logs as CSV |
| GET | `/api/v1/inbox/capabilities` | List Platform Interaction Capabilities & Connected Account Scopes |
| GET | `/api/v1/inbox/contacts` | List & Search Normalized Customer Contacts |
| PATCH | `/api/v1/inbox/contacts/{contact_id}` | Update Contact Details, Lead Status, Lead Score, or VIP Flag |
| POST | `/api/v1/inbox/contacts/{contact_id}/link` | Manually Link Verified Customer Identities Across Channels |
| GET | `/api/v1/inbox/conversations` | List & Search Unified Inbox Conversations |
| GET | `/api/v1/inbox/conversations/{conversation_id}` | Get Full Unified Conversation Thread, Notes & AI Drafts |
| PATCH | `/api/v1/inbox/conversations/{conversation_id}` | Update Conversation Status, Priority, Sentiment, Intent, or Lead State |
| POST | `/api/v1/inbox/conversations/{conversation_id}/ai-assist` | Generate Human-Reviewable AI Reply Draft, Summary, Translation, or Lead Analysis |
| POST | `/api/v1/inbox/conversations/{conversation_id}/assign` | Assign or Transfer Conversation to User or Team |
| POST | `/api/v1/inbox/conversations/{conversation_id}/items/{item_id}/moderate` | Execute Platform Moderation Action (Hide/Delete Comment, Delete Reply, Manual X Engage) |
| DELETE | `/api/v1/inbox/conversations/{conversation_id}/labels/{label_id}` | Detach Label from Conversation |
| POST | `/api/v1/inbox/conversations/{conversation_id}/labels/{label_id}` | Attach Label to Conversation |
| POST | `/api/v1/inbox/conversations/{conversation_id}/notes` | Add Strictly Private Internal Note with Optional @Mentions |
| PATCH | `/api/v1/inbox/conversations/{conversation_id}/notes/{note_id}` | Edit Internal Note |
| POST | `/api/v1/inbox/conversations/{conversation_id}/reply` | Send Capability-Guarded Outbound Reply (with Idempotency-Key) |
| GET | `/api/v1/inbox/labels` | List Inbox Labels |
| POST | `/api/v1/inbox/labels` | Create Inbox Label |
| GET | `/api/v1/inbox/reputation/analytics` | Get Google Business Review & Reputation Analytics |
| GET | `/api/v1/inbox/saved-replies` | List Reusable Saved Reply Templates |
| POST | `/api/v1/inbox/saved-replies` | Create Reusable Saved Reply Template |
| DELETE | `/api/v1/inbox/saved-replies/{reply_id}` | Delete Reusable Saved Reply Template |
| PATCH | `/api/v1/inbox/saved-replies/{reply_id}` | Update Reusable Saved Reply Template |
| GET | `/api/v1/inbox/saved-views` | List Saved Inbox Filter Views |
| POST | `/api/v1/inbox/saved-views` | Create Saved Inbox Filter View |
| GET | `/api/v1/inbox/sla-policies` | List Inbox SLA Policies |
| POST | `/api/v1/inbox/sla-policies` | Create Business-Hours & Priority-Aware SLA Policy |
| POST | `/api/v1/inbox/sla/scan` | Trigger Organization SLA Warning & Breach Escalation Scan |
| POST | `/api/v1/inbox/sync` | Synchronize & Normalize Connected Channel Interactions into Unified Inbox |

### WhatsApp Business Platform (Cloud API)

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/integrations/whatsapp/analytics/pricing/query` | Query Per-Message WhatsApp pricing_analytics (July 2025+ Model) |
| GET | `/api/v1/integrations/whatsapp/campaigns` | List WhatsApp Broadcast Campaigns |
| POST | `/api/v1/integrations/whatsapp/campaigns` | Create or Launch Consent-Gated Template Broadcast Campaign |
| POST | `/api/v1/integrations/whatsapp/campaigns/parse-recipients` | Parse CSV, XLSX (base64), or Pasted Recipients With Variable Mapping Preview |
| POST | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/cancel` | Cancel WhatsApp Campaign |
| POST | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/dispatch` | Execute Pending Recipients for WhatsApp Campaign |
| GET | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/funnel` | Get WhatsApp Campaign Delivery, Read, Reply & Suppression Funnel Metrics |
| POST | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/pause` | Pause Scheduled or Active WhatsApp Campaign |
| GET | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/recipients` | List Per-Recipient Campaign Statuses (Delivered, Opt-Out Skipped, 131049 Suppressed) |
| GET | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/recipients/export` | Export Campaign Per-Recipient Delivery Results as CSV |
| POST | `/api/v1/integrations/whatsapp/campaigns/{campaign_id}/resume` | Resume Paused WhatsApp Campaign |
| GET | `/api/v1/integrations/whatsapp/capabilities` | List Verified WhatsApp Cloud API Capabilities & Policy Guardrails |
| GET | `/api/v1/integrations/whatsapp/contacts` | List WhatsApp Contacts & Opt-In Registry |
| POST | `/api/v1/integrations/whatsapp/contacts` | Create or Update WhatsApp Contact & Opt-In Consent Status |
| PATCH | `/api/v1/integrations/whatsapp/contacts/{contact_id}/opt-status` | Update Contact Opt-In / Opt-Out Status With Audit Reason |
| GET | `/api/v1/integrations/whatsapp/conversations` | List WhatsApp Inbox Conversations with 24h CSW & 72h FEP Timers |
| PATCH | `/api/v1/integrations/whatsapp/conversations/{conversation_id}` | Update Conversation Assignment, Inbox Status, or Mark Read |
| GET | `/api/v1/integrations/whatsapp/conversations/{conversation_id}/messages` | List Conversation Message Timeline & Delivery Receipts |
| GET | `/api/v1/integrations/whatsapp/drip-sequences` | List Multi-Day WhatsApp Drip Follow-Up Sequences |
| POST | `/api/v1/integrations/whatsapp/drip-sequences` | Create Multi-Day WhatsApp Drip Follow-Up Sequence |
| POST | `/api/v1/integrations/whatsapp/drip-sequences/{sequence_id}/enroll` | Enroll Contacts Into Multi-Day Drip Sequence |
| GET | `/api/v1/integrations/whatsapp/drip-sequences/{sequence_id}/enrollments` | List Contact Progression in a Drip Sequence |
| POST | `/api/v1/integrations/whatsapp/drip-sequences/{sequence_id}/run-due` | Execute Due Drip Follow-Up Steps Now |
| PATCH | `/api/v1/integrations/whatsapp/drip-sequences/{sequence_id}/status` | Activate or Pause a Drip Follow-Up Sequence |
| POST | `/api/v1/integrations/whatsapp/embedded-signup/complete` | Complete Embedded Signup or System User Onboarding + Subscribed Apps & PIN Register |
| GET | `/api/v1/integrations/whatsapp/groups/eligibility` | Get Official Meta WhatsApp Groups API Eligibility & Feature Flag State |
| GET | `/api/v1/integrations/whatsapp/lead-radar` | List Quiet / Cold WhatsApp Buyer Chats for Recovery Nudges |
| POST | `/api/v1/integrations/whatsapp/lead-radar/{conversation_id}/nudge` | Send Lead Radar Recovery Nudge to Idle Chat |
| GET | `/api/v1/integrations/whatsapp/mappings` | List WhatsApp Business / Branch Mappings |
| POST | `/api/v1/integrations/whatsapp/mappings` | Map WhatsApp Business Phone Number to SocionAI Business / Branch |
| POST | `/api/v1/integrations/whatsapp/media/presign` | Presign S3 Media Staging URL with Official WhatsApp Size/MIME Checks |
| POST | `/api/v1/integrations/whatsapp/media/{media_asset_id}/complete` | Finalize S3 Staging & Upload Media Asset to Meta Cloud API /{phone_number_id}/media |
| POST | `/api/v1/integrations/whatsapp/messages/send` | Send WhatsApp Cloud API Message (Template, Text, Media, Interactive, Location) |
| GET | `/api/v1/integrations/whatsapp/notifications` | List WhatsApp Operator Alerts (Inbound, 131049, Rejections, Quality, Low Wallet) |
| POST | `/api/v1/integrations/whatsapp/notifications/{notification_id}/read` | Mark WhatsApp Operator Notification as Read |
| POST | `/api/v1/integrations/whatsapp/oauth/authorize` | Initiate WhatsApp Embedded Signup or OAuth 2.0 Authorization |
| POST | `/api/v1/integrations/whatsapp/oauth/callback` | Complete WhatsApp OAuth Callback & Discover WABA Assets |
| GET | `/api/v1/integrations/whatsapp/opt-outs/export` | Export Opted-Out / Unsubscribed WhatsApp Contacts as CSV |
| GET | `/api/v1/integrations/whatsapp/phone-numbers` | List Registered WhatsApp Business Phone Numbers |
| GET | `/api/v1/integrations/whatsapp/phone-numbers/{phone_db_id}/ai-agent` | Get 24/7 RAG AI Agent Configuration for WhatsApp Phone Number |
| PATCH | `/api/v1/integrations/whatsapp/phone-numbers/{phone_db_id}/ai-agent` | Update 24/7 RAG AI Agent Binding, Mode & Handoff Thresholds |
| POST | `/api/v1/integrations/whatsapp/phone-numbers/{phone_db_id}/ai-agent/test` | Test 24/7 RAG AI Agent Reply & Human Handoff Decision |
| PATCH | `/api/v1/integrations/whatsapp/phone-numbers/{phone_db_id}/profile` | Update WhatsApp Business Profile Metadata |
| POST | `/api/v1/integrations/whatsapp/phone-numbers/{phone_db_id}/register` | Register Cloud API Phone Number with 6-Digit PIN (Never Persisted) |
| GET | `/api/v1/integrations/whatsapp/status` | Get WhatsApp Business Cloud API Integration Status |
| GET | `/api/v1/integrations/whatsapp/sync-logs` | List WhatsApp Webhook & Sync Audit Logs |
| GET | `/api/v1/integrations/whatsapp/templates` | List WhatsApp Message Templates |
| POST | `/api/v1/integrations/whatsapp/templates` | Create WhatsApp Message Template on WABA |
| POST | `/api/v1/integrations/whatsapp/templates/sync` | Sync Message Templates from Meta WABA |
| DELETE | `/api/v1/integrations/whatsapp/templates/{template_id}` | Delete WhatsApp Message Template (Requires confirm=true) |
| POST | `/api/v1/integrations/whatsapp/unsupported-actions` | Explicit Guard Rejecting Unsupported Cloud API Actions (HTTP 422) |
| GET | `/api/v1/integrations/whatsapp/wabas` | List Connected WhatsApp Business Accounts |
| POST | `/api/v1/integrations/whatsapp/wabas/discover` | Discover WABAs & Phone Numbers for Existing Connection |
| GET | `/api/v1/integrations/whatsapp/wallet` | Get Prepaid WhatsApp Messaging Wallet Balance & Ledger |
| POST | `/api/v1/integrations/whatsapp/wallet/top-up` | Top Up Prepaid WhatsApp Messaging Wallet |
| GET | `/api/v1/integrations/whatsapp/webhooks` | WhatsApp Cloud API Webhook Challenge Verification (hub.challenge) |
| POST | `/api/v1/integrations/whatsapp/webhooks` | Ingest Verified WhatsApp Cloud API Webhook (X-Hub-Signature-256) |

### X (Twitter) API v2

| Method | Path | Operation |
| --- | --- | --- |
| GET | `/api/v1/integrations/x/accounts` | List Connected X Accounts |
| POST | `/api/v1/integrations/x/accounts/discover` | Discover & Sync Connected X Account Profile via GET /2/users/me |
| PATCH | `/api/v1/integrations/x/accounts/{x_account_db_id}/sync-policy` | Configure Tier-Aware Adaptive Polling Interval (1800s default; >=300s Pro/Enterprise/BYOK) |
| GET | `/api/v1/integrations/x/analytics` | List Persisted X Account & Post Analytics Snapshots |
| POST | `/api/v1/integrations/x/analytics/sync` | Sync X Account & Post Metrics (Capturing 30-Day Author Non-Public Metrics) |
| GET | `/api/v1/integrations/x/capabilities` | List Verified X API v2 Capabilities & Tier/Policy Constraints |
| PUT | `/api/v1/integrations/x/connections/{connection_id}/byok` | Configure or Rotate Encrypted Tenant BYOK X App Credentials |
| GET | `/api/v1/integrations/x/conversations/{conversation_id}` | Retrieve Conversation Thread Items via conversation_id |
| GET | `/api/v1/integrations/x/mappings` | List Active X Business/Branch Mappings |
| POST | `/api/v1/integrations/x/mappings` | Map X Account to SocionAI Business or Branch Location |
| DELETE | `/api/v1/integrations/x/mappings/{mapping_id}` | Remove X Business/Branch Mapping |
| POST | `/api/v1/integrations/x/media/presign-upload` | Presign Direct S3 Upload URL for X Image/GIF/Video Asset |
| POST | `/api/v1/integrations/x/media/register` | Register S3 or SSRF-Validated HTTPS Media & Execute Native v2 Chunked Upload |
| GET | `/api/v1/integrations/x/mentions` | List Synced X Mentions & Replies |
| POST | `/api/v1/integrations/x/mentions/sync` | Sync X Mentions via GET /2/users/:id/mentions |
| POST | `/api/v1/integrations/x/mentions/{mention_id}/reply` | Send Manual Human-Initiated Reply to an X Mention (No Auto-Reply) |
| POST | `/api/v1/integrations/x/oauth/authorize` | Initiate X OAuth 2.0 + PKCE Authorization (Platform or Tenant BYOK) |
| POST | `/api/v1/integrations/x/oauth/callback` | Complete X OAuth 2.0 + PKCE Callback & Discover Connected Account |
| GET | `/api/v1/integrations/x/posts` | List X Posts & Threads |
| POST | `/api/v1/integrations/x/posts` | Create, Schedule, or Immediately Publish X Post or Sequential Thread |
| DELETE | `/api/v1/integrations/x/posts/{post_id}` | Cancel Draft/Scheduled Post or Delete Published Tweet/Thread via DELETE /2/tweets/:id |
| PATCH | `/api/v1/integrations/x/posts/{post_id}` | Update Draft or Scheduled X Post (Blocks Published Post Mutation per X API v2) |
| POST | `/api/v1/integrations/x/posts/{post_id}/publish` | Immediately Publish X Post/Thread or Resume Partially Failed Thread |
| POST | `/api/v1/integrations/x/posts/{post_id}/retry` | Retry Failed or Partially Failed X Post / Thread Safely |
| POST | `/api/v1/integrations/x/posts/{post_id}/schedule` | Schedule Draft X Post or Thread via SocionAI Celery Beat |
| GET | `/api/v1/integrations/x/search/monitors` | List Saved X Search Monitors |
| POST | `/api/v1/integrations/x/search/monitors` | Create Budget-Capped Saved 7-Day X Search Monitor |
| DELETE | `/api/v1/integrations/x/search/monitors/{monitor_id}` | Deactivate X Search Monitor |
| POST | `/api/v1/integrations/x/search/monitors/{monitor_id}/run` | Execute Saved X Search Monitor Within Daily FinOps Read Budget |
| POST | `/api/v1/integrations/x/search/recent` | Execute Quota-Controlled 7-Day X Search (/2/tweets/search/recent) |
| GET | `/api/v1/integrations/x/status` | Get X Integration Status, BYOK Summary & Adaptive Sync Policy |
| GET | `/api/v1/integrations/x/sync-logs` | List X Sync Execution & Estimated Read-Unit Logs |
| DELETE | `/api/v1/integrations/x/tweets/{tweet_id}/like` | Manually Remove Like from an X Post |
| POST | `/api/v1/integrations/x/tweets/{tweet_id}/like` | Manually Like an X Post (Operator Action Only) |
| DELETE | `/api/v1/integrations/x/tweets/{tweet_id}/repost` | Manually Undo Repost on an X Post |
| POST | `/api/v1/integrations/x/tweets/{tweet_id}/repost` | Manually Repost an X Post (Operator Action Only) |
| GET | `/api/v1/integrations/x/webhooks` | Verify X Webhook CRC Challenge (crc_token -> sha256=<base64>) |
| POST | `/api/v1/integrations/x/webhooks` | Ingest Verified X Activity Webhook Event via Prompt 17 WebhookEvent |

### YouTube Data & Analytics

| Method | Path | Operation |
| --- | --- | --- |
| POST | `/api/v1/integrations/youtube/analytics/compare` | Compare Multiple YouTube Videos Across Date Range |
| POST | `/api/v1/integrations/youtube/analytics/query` | Query YouTube Analytics API v2 Reports (Channel, Video & Daily Trends) |
| GET | `/api/v1/integrations/youtube/analytics/records` | List Stored YouTube Analytics Reports |
| GET | `/api/v1/integrations/youtube/capabilities` | List Verified YouTube Data & Analytics Capabilities |
| GET | `/api/v1/integrations/youtube/channels` | List Connected YouTube Channels |
| GET | `/api/v1/integrations/youtube/channels/{channel_db_id}` | Get Connected YouTube Channel Detail |
| POST | `/api/v1/integrations/youtube/channels/{channel_db_id}/disconnect` | Disconnect YouTube Channel & Revoke Unused Google Token |
| GET | `/api/v1/integrations/youtube/channels/{channel_db_id}/health` | Verify YouTube Channel Token & Scope Health |
| POST | `/api/v1/integrations/youtube/channels/{channel_db_id}/sync-metadata` | Synchronize YouTube Channel Metadata & Statistics |
| POST | `/api/v1/integrations/youtube/channels/{channel_db_id}/websub/subscribe` | Subscribe YouTube Channel Atom Feed to Google WebSub Hub |
| GET | `/api/v1/integrations/youtube/comments` | List Synchronized YouTube Comments |
| POST | `/api/v1/integrations/youtube/comments/sync` | Synchronize YouTube Comment Threads & Replies |
| POST | `/api/v1/integrations/youtube/comments/{comment_db_id}/ai-suggest` | Generate Review-Only AI Reply Draft (Never Auto-Publishes) |
| POST | `/api/v1/integrations/youtube/comments/{comment_db_id}/moderate` | Moderate YouTube Comment (Channel Owner Permission Required) |
| POST | `/api/v1/integrations/youtube/comments/{comment_db_id}/reply` | Publish Manual Human Reply to YouTube Comment |
| POST | `/api/v1/integrations/youtube/discover` | Discover Eligible YouTube Channels & Separate Google OIDC Identity |
| GET | `/api/v1/integrations/youtube/mappings` | List YouTube-to-Business Mappings |
| POST | `/api/v1/integrations/youtube/mappings` | Map YouTube Channel to SocionAI Business / Branch |
| DELETE | `/api/v1/integrations/youtube/mappings/{mapping_id}` | Deactivate YouTube Business/Branch Mapping |
| POST | `/api/v1/integrations/youtube/media/presign` | Generate Pre-signed S3 Upload Session for YouTube Video |
| GET | `/api/v1/integrations/youtube/media/sessions` | List YouTube Upload Sessions |
| POST | `/api/v1/integrations/youtube/media/{upload_session_id}/complete` | Finalize Media Upload Object Readiness |
| POST | `/api/v1/integrations/youtube/oauth/authorize` | Initiate Google OAuth 2.0 Authorization for YouTube (with PKCE & select_account) |
| POST | `/api/v1/integrations/youtube/oauth/callback` | Complete Google OAuth Callback & Discover Eligible YouTube Channels |
| GET | `/api/v1/integrations/youtube/playlists` | List Channel Playlists |
| POST | `/api/v1/integrations/youtube/playlists` | Create YouTube Playlist |
| POST | `/api/v1/integrations/youtube/playlists/sync` | Synchronize Channel Playlists |
| PATCH | `/api/v1/integrations/youtube/playlists/{playlist_db_id}` | Update YouTube Playlist Metadata |
| GET | `/api/v1/integrations/youtube/playlists/{playlist_db_id}/items` | List Videos Inside Playlist |
| POST | `/api/v1/integrations/youtube/playlists/{playlist_db_id}/items` | Add Video to Playlist |
| DELETE | `/api/v1/integrations/youtube/playlists/{playlist_db_id}/items/{item_db_id}` | Remove Video from Playlist (Requires Explicit confirm=true) |
| GET | `/api/v1/integrations/youtube/status` | Get YouTube Integration Status & Daily Quota Summary |
| POST | `/api/v1/integrations/youtube/sync` | Trigger Quota-Aware Full YouTube Synchronization |
| GET | `/api/v1/integrations/youtube/sync-logs` | List YouTube Sync & Quota Telemetry Logs |
| GET | `/api/v1/integrations/youtube/unsupported/brand-account-managers` | Brand Account Manager Roster Discovery (Not Exposed by Official API) |
| POST | `/api/v1/integrations/youtube/unsupported/live-streams` | YouTube Live Streaming (Explicitly Unsupported / Out of Scope) |
| POST | `/api/v1/integrations/youtube/unsupported/shorts` | Dedicated Shorts Endpoint Does Not Exist (Use Standard /videos Endpoint) |
| GET | `/api/v1/integrations/youtube/videos` | List YouTube Videos |
| POST | `/api/v1/integrations/youtube/videos` | Create, Schedule, or Upload YouTube Video / Short |
| DELETE | `/api/v1/integrations/youtube/videos/{video_db_id}` | Permanently Delete YouTube Video (Requires Explicit confirm=true) |
| GET | `/api/v1/integrations/youtube/videos/{video_db_id}` | Get YouTube Video Detail |
| PATCH | `/api/v1/integrations/youtube/videos/{video_db_id}` | Update Editable YouTube Video Metadata / Privacy |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/approve` | Approve YouTube Video for Publication |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/cancel` | Cancel Pre-Publication YouTube Video |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/captions` | Upload Caption / Subtitle Track for YouTube Video |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/publish-now` | Execute Immediate Upload & Processing Verification for YouTube Video |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/refresh-status` | Poll YouTube Processing & Publication Verification Status |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/retry` | Retry Failed YouTube Resumable Upload |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/schedule` | Schedule or Reschedule YouTube Video Publication |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/submit-approval` | Submit YouTube Video Draft for Approval |
| POST | `/api/v1/integrations/youtube/videos/{video_db_id}/thumbnail` | Upload Custom Thumbnail for Uploaded YouTube Video |
