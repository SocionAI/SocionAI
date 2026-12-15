# Database Design & Schema Architecture

Prompt 33 stabilization adds reversible migration `20261130_0023`, changing only
the `platform_deployments.status` default to QUEUED. It preserves all existing
records and RLS policies. See [ADR-0014](../adr/0014-audit-evidence-and-release-execution-truth.md).

**Document ID:** `DB-DES-001`  
**Classification:** Relational Data Model Specification  
**Database Engine:** PostgreSQL 16 (with Row-Level Security & pgvector)  
**ORM / Migration Engine:** SQLAlchemy 2.0 (asyncpg) + Alembic  

---

## 1. Master Entity-Relationship Overview

```mermaid
erDiagram
    TENANTS ||--o{ ORGANIZATIONS : owns
    ORGANIZATIONS ||--o{ BUSINESSES : contains
    BUSINESSES ||--o{ LOCATIONS : operates
    LOCATIONS ||--o{ CHANNEL_ACCOUNTS : binds
    TENANTS ||--o{ USERS : employs
    USERS ||--o{ USER_ROLE_ASSIGNMENTS : assigned
    LOCATIONS ||--o{ PUBLISHING_POSTS : schedules
    PUBLISHING_POSTS ||--o{ POST_TARGETS : targets
    PUBLISHING_POSTS ||--o{ POST_MEDIA : attaches
    LOCATIONS ||--o{ REPUTATION_REVIEWS : receives
    REPUTATION_REVIEWS ||--o{ REVIEW_REPLIES : answers
    TENANTS ||--o{ TENANT_SUBSCRIPTIONS : bills
    TENANTS ||--o{ USAGE_METERS : meters
    BUSINESSES ||--o{ AI_PROMPT_TEMPLATES : customizes
```

---

## 2. Core Schema Domains

### 2.1 Tenancy & Organization Cluster
1. `tenants`: Root enterprise or commercial subscriber account.
2. `organizations`: Corporate divisions or agency client groups.
3. `businesses`: Individual client brands with brand voice and industry profile.
4. `locations`: Physical or regional branch entities bound to social accounts.

### 2.2 Identity & Access Control Cluster
1. `users`: Universal identity table (email, password hash, status).
2. `roles`: Role definitions (SuperAdmin, AgencyOwner, BrandManager, Reviewer).
3. `permissions`: Atomic permission keys (`posts:publish`, `reviews:reply`, `billing:manage`).
4. `user_role_assignments`: Scoped mapping of users to roles across specific hierarchy nodes.

### 2.3 Channel & Credential Vault Cluster
1. `channel_accounts`: Registered third-party account metadata (provider, account ID, display name).
2. `channel_credentials`: Encrypted OAuth tokens (AES-256-GCM cipher, IV, auth tag, expiry).
   - **GBP (`20261125_0008`), Meta (`20261125_0009`), & LinkedIn (`20261125_0010`):** Provider domain clusters enforcing PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` on `organization_id` and composite `(organization_id, created_at DESC)` B-Tree indexes.

### 2.4 Publishing & Content Operations Cluster
1. `publishing_posts`: Master post record (body copy, status, scheduled timestamp, author).
2. `post_targets`: Platform-specific delivery status and external post IDs (GBP, Meta, LinkedIn, X).
3. `post_media`: Uploaded or AI-generated image/video assets with S3 storage paths.

### 2.5 Reputation & Reviews Cluster
1. `reputation_reviews`: Ingested customer reviews (reviewer name, star rating, text, review date).
2. `review_replies`: Draft and published review responses with AI sentiment metadata.

### 2.6 Subscriptions & Usage Metering Cluster
1. `subscription_plans`: Plan definitions (Starter, Professional, Agency, Enterprise).
2. `tenant_subscriptions`: Active Stripe subscription state and renewal dates.
3. `usage_meters`: Aggregated monthly token, image, and location resource counters.

---

## 3. Indexing & Performance Strategy

1. **Mandatory Tenant B-Tree Indexes:** Every tenant-scoped table has a composite index on `(tenant_id, created_at DESC)`.
2. **Channel Lookup Optimization:** B-Tree unique index on `(location_id, channel_provider, external_account_id)`.
3. **Partitioning Strategy for Event Tables:** `publishing_logs` and `analytics_metric_snapshots` are partitioned by month (`PARTITION BY RANGE (created_at)`), enabling instant data retention pruning.
4. **External Integration Domain Schemas (`20261125_0008` – `20261125_0011`):** Provider modules (`gbp/`, `meta/`, `linkedin/`, `x/`) enforce `ENABLE + FORCE ROW LEVEL SECURITY` via `app.current_organization_id` and store BYOK/OAuth secrets solely as AES-256-GCM ciphertexts with unique 12-byte IVs.

### Prompt 22: YouTube Data API v3 & YouTube Analytics API v2 (`20261125_0012`)

- **Tables Added (10 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `youtube_channels`, `youtube_business_mappings`, `youtube_upload_sessions`, `youtube_videos`, `youtube_playlists`, `youtube_playlist_items`, `youtube_comments`, `youtube_analytics_records`, `youtube_sync_checkpoints`, `youtube_sync_logs`.
- **Mandatory Indexing & Constraints:** Every foreign key is accompanied by a B-tree index, every table carries a composite `(organization_id, created_at DESC)` index, and unique channel/video/playlist/checkpoint keys enforce idempotency and prevent duplicates.

### Prompt 23: Pinterest API v5 Integration (`20261125_0013`)

- **Tables Added (8 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `pinterest_accounts`, `pinterest_business_mappings`, `pinterest_boards`, `pinterest_media_uploads`, `pinterest_pins`, `pinterest_analytics_records`, `pinterest_sync_checkpoints`, `pinterest_sync_logs`.
- **Mandatory Indexing & Constraints:** Every foreign key is indexed, every table includes a composite `(organization_id, created_at DESC)` index, and unique account/board/checkpoint keys plus `(organization_id, idempotency_key)` on `pinterest_pins` enforce tenant isolation and idempotency.

### Prompt 24: Meta WhatsApp Business Platform Cloud API v25.0 (`20261125_0014`)

- **Tables Added (15 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `whatsapp_accounts`, `whatsapp_phone_numbers`, `whatsapp_business_mappings`, `whatsapp_templates`, `whatsapp_contacts`, `whatsapp_conversations`, `whatsapp_media_assets`, `whatsapp_campaigns`, `whatsapp_messages`, `whatsapp_campaign_recipients`, `whatsapp_wallet_accounts`, `whatsapp_wallet_transactions`, `whatsapp_analytics_records`, `whatsapp_sync_logs`, `whatsapp_notifications`.
- **Mandatory Indexing & Constraints:** Every foreign key has a dedicated B-tree index, all 15 tables carry a composite `(organization_id, created_at DESC)` index, unique WABA/phone/template/contact/conversation/wallet keys prevent duplicates, plaintext 6-digit registration PINs and S3 keys are never exposed in responses, and two-phase prepaid wallet accounting integrates directly with webhook receipts and `131049` non-billing suppression refunds.

### Prompt 25: Google Ads API v26 Integration (`20261125_0015`)

- **Tables Added (10 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `google_ads_accounts`, `google_ads_business_mappings`, `google_ads_budgets`, `google_ads_campaigns`, `google_ads_ad_groups`, `google_ads_ads`, `google_ads_keywords`, `google_ads_conversion_actions`, `google_ads_performance_records`, `google_ads_sync_checkpoints`.
- **Mandatory Indexing & Constraints:** Every foreign key is accompanied by a B-tree index, every table carries a composite `(organization_id, created_at DESC)` index, monetary values use 64-bit `BigInteger` micros paired with `currency_code`, and `idempotency_key` unique scoping prevents duplicate campaign/budget/ad creation retries.

### Prompt 26: Google Analytics 4 (GA4) Integration (`20261125_0016`)

- **Tables Added (8 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `google_analytics_accounts`, `google_analytics_properties`, `google_analytics_business_mappings`, `google_analytics_data_streams`, `google_analytics_report_definitions`, `google_analytics_report_executions`, `google_analytics_metric_records`, `google_analytics_sync_checkpoints`.
- **Mandatory Indexing & Constraints:** Every foreign key carries a B-tree index, every table includes a composite `(organization_id, created_at DESC)` index, `Numeric(18, 6)` stores metric values paired with `currency_code` and `freshness_note`, and `uq_ga4_metric_idempotent_row` guarantees idempotent metric upserts via canonical `dimension_fingerprint`.

## 12. AI Creative Studio Schema (`20261125_0017`)

- Global provider/model catalogs (`ai_providers`, `ai_models`, `ai_model_capabilities`, `ai_system_prompt_templates`) separate platform model governance from tenant data.
- Eleven tenant-scoped tables (`ai_provider_configurations`, `ai_prompt_templates`, `ai_prompt_template_versions`, `ai_brand_voice_profiles`, `ai_content_folders`, `ai_content_jobs`, `ai_generated_contents`, `ai_content_versions`, `ai_generated_media_assets`, `ai_usage_records`, `ai_audit_logs`) enforce `organization_id` with `ENABLE + FORCE ROW LEVEL SECURITY`, B-tree FK indexes, composite `(organization_id, created_at DESC)`, AES-256-GCM encrypted credentials/system instructions, and S3 keys for media blobs.

## 13. Content Calendar & Publishing Scheduler Schema (`20261125_0018`)

- **Tables Added (6 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `publishing_media_assets`, `content_schedules`, `publishing_targets`, `publishing_attempts`, `publishing_notifications`, `publishing_audit_logs`.
- **Mandatory Indexing & Constraints:** Every foreign key carries a B-tree index, all 6 tables include composite `(organization_id, created_at DESC)` indexes, due-target scanning is indexed via `(organization_id, status, scheduled_at_utc)`, `content_schedules` enforces unique `(organization_id, idempotency_key)`, and `publishing_notifications` enforces `(organization_id, dedup_key)` to guarantee zero duplicate notifications across retries or worker restarts.

## 14. Unified Social Inbox & Customer Engagement Schema (`20261125_0020`)

- **Tables Added (12 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`):**
  `inbox_contacts`, `inbox_sla_policies`, `inbox_conversations`, `inbox_items`, `inbox_labels`, `inbox_conversation_labels`, `inbox_internal_notes`, `inbox_assignment_history`, `inbox_saved_views`, `inbox_saved_replies`, `inbox_ai_drafts`, `inbox_audit_logs`.
- **Mandatory Indexing & Constraints:** Every foreign key has an explicit B-tree index, all 12 tables carry composite `(organization_id, created_at DESC)` indexes, `(organization_id, platform, external_conversation_id)` and `(organization_id, conversation_id, external_interaction_id)` guarantee idempotent webhook/sync normalization, `(organization_id, idempotency_key)` prevents duplicate outbound replies, and `inbox_internal_notes` remain strictly segregated from outbound provider tables.

## 15. Enterprise Release Governance, Environments & Support Schema (`20261125_0021`)

- **Platform Governance Tables Added (10 Global Entities + 1 Tenant RLS Table):**
  - Global Control Plane (`10`): `platform_releases`, `platform_environments`, `release_promotion_requests`, `release_approvals`, `platform_backup_records`, `platform_deployments`, `platform_test_runs`, `platform_monitoring_alerts`, `platform_feature_flags`, `platform_ops_audit_logs`.
  - Tenant-Scoped (`ENABLE + FORCE ROW LEVEL SECURITY`, total enforced RLS tables = **145**): `platform_support_tickets` with B-tree FK indexes and composite `(organization_id, created_at DESC)`.
- **Additive Schema Extensions:** Added `users.platform_role` (`SUPER_ADMIN`, `RELEASE_MANAGER`, `QA_APPROVER`, `PROD_APPROVER`, `OPS_ADMIN`, `SUPPORT_ADMIN`) and `ai_providers` encrypted vault columns (`platform_api_key_encrypted`, `platform_api_key_masked`, `platform_key_version`, `default_rate_limit_rpm`, `updated_by_user_id`).

## 16. Campaign Management & Email OTP Schema (`20261129_0022`)

- **Global Identity Security & Audit Tables (2):** `email_otp_challenges` (salted HMAC-SHA256 OTP hashes, expiry, max-attempts lock, cooldown timestamp) and `email_delivery_logs` (sanitized delivery status & message IDs; zero OTP secrets).
- **Campaign Tables Added (13 Tenant-Scoped Entities with `ENABLE + FORCE ROW LEVEL SECURITY`, total enforced RLS tables = **158**):**
  `campaigns`, `campaign_channels`, `campaign_asset_links`, `campaign_audience_segments`, `campaign_audience_links`, `campaign_budgets`, `campaign_budget_allocations`, `campaign_utm_configs`, `campaign_metric_snapshots`, `campaign_status_history`, `campaign_tasks`, `campaign_comments`, `campaign_activities`.
- **Indexing & Integrity:** All 13 tables enforce `(organization_id, created_at DESC)` composite indexes, explicit FK B-tree indexes, unique `(organization_id, code)` and `(organization_id, idempotency_key)` on `campaigns`, unique `(campaign_id, provider_key, metric_date, source_type)` on `campaign_metric_snapshots`, and unique `(campaign_id)` on `campaign_budgets`.


## 17. Application role enforcement

Tenant policy flags are insufficient when connections use a PostgreSQL superuser
or a role with BYPASSRLS. Application API and background connections now reject
privileged or unverifiable role identities. Alembic uses a separate migration
connection; the Compose migration job owns administrator credentials, while
runtime services use a restricted DML role. See
[ADR-0015](../adr/0015-application-database-role-isolation.md). Existing database
volumes and roles are preserved; safely provision a restricted application role
before restarting an installation that previously used administrator credentials.


## 18. Authorized session context across transactions

Owned API and shared worker sessions reapply their verified organization UUID
through a transaction-local setting when each new transaction begins. Close, reset
and invalidate clear that session authorization. Pool cleanup and restricted-role
checks remain mandatory. This changes session lifecycle behavior without relaxing
RLS policies or requiring a schema migration; see
[ADR-0019](../adr/0019-authorized-organization-session-context.md).


## Marketing Automation additive schema

Migration `20261201_0024` adds `domain_events`, `automation_workflows`,
`automation_versions`, `automation_runs`, `automation_steps` and
`automation_commands`. Each stores organization and tenant UUIDs constrained to
match, forces RLS for reads/writes, and indexes tenant/organization creation order.
Tenant/parent composite foreign keys protect versions, runs and steps. Published
versions reject database updates/deletes. Workflow/event-root and run/node unique
constraints prevent feedback re-entry and repeated step identities. Command receipts
bind request hashes and actors. No credentials or inbound message bodies enter event facts.

Rollback preserves all additive tables and history; re-upgrade checks retained
columns and isolation protections. It does not remove data or deploy older application
binaries. See [ADR 0028](../adr/0028-durable-marketing-workflows.md).

## Consolidated Analytics, BI & Reporting schema (`20261202_0025`)

Migration `20261202_0025` introduces 2 global catalog tables (`analytics_metric_definitions`, `bi_report_templates`) and 9 forced-RLS tenant tables (`analytics_daily_rollups`, `analytics_sync_runs`, `analytics_settings`, `bi_report_definitions`, `bi_scheduled_reports`, `bi_report_recipients`, `bi_report_executions`, `analytics_ai_insights`, `analytics_audit_logs`) using `ENABLE` + `FORCE ROW LEVEL SECURITY` bound to `NULLIF(current_setting('app.current_organization_id', true), '')::uuid`, with composite `(organization_id, created_at DESC)` and idempotent unique rollup keys. See [ADR-0029](../adr/0029-consolidated-analytics-bi-and-reporting.md).

## Enterprise CRM & Customer Lifecycle schema (`20261202_0026`)

Migration `20261202_0026` (`down_revision = "20261202_0025"`) introduces 26 forced-RLS tenant-scoped tables in `apps/backend/app/modules/crm/models.py`: `crm_settings`, `crm_lifecycle_stages`, `crm_tags`, `crm_custom_fields`, `crm_companies`, `crm_contacts`, `crm_contact_tags`, `crm_consent_records`, `crm_lead_sources`, `crm_lead_assignment_rules`, `crm_scoring_rules`, `crm_leads`, `crm_pipelines`, `crm_pipeline_stages`, `crm_opportunities`, `crm_opportunity_products`, `crm_opportunity_stage_history`, `crm_activities`, `crm_segments`, `crm_segment_membership_history`, `crm_lifecycle_history`, `crm_merge_history`, `crm_communication_logs`, `crm_import_jobs`, `crm_export_jobs`, and `crm_audit_logs`. Every table enforces `ENABLE` + `FORCE ROW LEVEL SECURITY` bound to `NULLIF(current_setting('app.current_organization_id', true), '')::uuid`, B-tree indexes on foreign keys, and composite `(organization_id, created_at DESC)` indexes. See [ADR-0030](../adr/0030-enterprise-crm-and-customer-lifecycle.md) and [Enterprise CRM Architecture](../crm/ENTERPRISE_CRM_ARCHITECTURE.md).

## Enterprise SEO & SMO schema (`20261203_0027`)

Migration `20261203_0027` (`down_revision = "20261202_0026"`) introduces 23 forced-RLS tenant-scoped SEO & SMO tables (`seo_settings`, `seo_projects`, `seo_websites`, `seo_website_locations`, `seo_domains`, `seo_domain_verifications`, `seo_audit_schedules`, `seo_audit_jobs`, `seo_audit_execution_logs`, `seo_page_snapshots`, `seo_audit_results`, `seo_issues`, `seo_keyword_groups`, `seo_keywords`, `seo_keyword_observations`, `seo_competitor_domains`, `seo_competitor_snapshots`, `seo_backlink_providers`, `seo_backlink_observations`, `seo_social_optimization_reports`, `seo_recommendations`, `seo_recommendation_history`, `seo_audit_logs`) using `ENABLE` + `FORCE ROW LEVEL SECURITY` bound to `NULLIF(current_setting('app.current_organization_id', true), '')::uuid`, B-tree FK indexes, and `(organization_id, created_at DESC)` indexes. See [ADR-0031](../adr/0031-enterprise-seo-and-smo-architecture.md).

## Platform Service & OAuth Vault schema (`20261215_0030`)

Migration `20261215_0030` (`down_revision = "20261203_0029"`) introduces the global non-tenant `platform_service_configs` table storing OAuth App IDs/metadata (`google_oauth`, `meta_oauth`, `linkedin_oauth`, `x_oauth`, `youtube_oauth`, `pinterest_oauth`, `whatsapp_oauth`, `google_calendar`, `smtp_email`, `stripe_billing`, `razorpay_billing`, `webhook_security`), masked secret hints, test telemetry timestamps, and AES-256-GCM encrypted secrets (`TokenVaultService` with unique 12-byte IVs and service-scoped AAD).
