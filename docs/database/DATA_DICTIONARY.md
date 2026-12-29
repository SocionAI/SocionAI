# Data Dictionary

Prompt 33 revision `20261130_0023` changes the default of
`platform_deployments.status` from SUCCEEDED to QUEUED. Historical rows remain
unchanged. `started_at` remains required and records request creation/dispatch;
`completed_at` stays null until execution is verified. No tenant policy changes.

**Document ID:** `DB-DICT-001`  
**Classification:** Comprehensive Column-Level Database Specification  
**Database Engine:** PostgreSQL 16  

---

## 1. Tenancy Tables

### Table: `tenants`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | Unique tenant identifier. |
| `name` | `VARCHAR(255)` | `NOT NULL` | Legal enterprise or agency company name. |
| `slug` | `VARCHAR(100)` | `NOT NULL, UNIQUE` | Subdomain or URL-safe slug. |
| `tier` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'STARTER'` | Active subscription plan tier. |
| `environment_mode` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'SAAS'` | Mode: `ENTERPRISE`, `SAAS`, `SANDBOX`. |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Tenant operational status. |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Creation timestamp. |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Last update timestamp. |

### Table: `locations`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | Unique location identifier. |
| `tenant_id` | `UUID` | `NOT NULL, FK -> tenants(id)` | Tenant boundary key (Indexed, RLS). |
| `business_id` | `UUID` | `NOT NULL, FK -> businesses(id)` | Parent brand/business entity. |
| `name` | `VARCHAR(255)` | `NOT NULL` | Location display name (e.g. "Downtown Store"). |
| `timezone` | `VARCHAR(100)` | `NOT NULL, DEFAULT 'UTC'` | Standard IANA timezone string. |
| `address_country` | `VARCHAR(2)` | `NOT NULL, DEFAULT 'US'` | ISO 3166-1 alpha-2 country code. |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Location active status. |

---

## 2. Publishing Tables

### Table: `publishing_posts`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | Unique post identifier. |
| `tenant_id` | `UUID` | `NOT NULL, FK -> tenants(id)` | Tenant boundary key (Indexed, RLS). |
| `location_id` | `UUID` | `NOT NULL, FK -> locations(id)` | Originating business location. |
| `author_id` | `UUID` | `NOT NULL, FK -> users(id)` | Author user identifier. |
| `content_text` | `TEXT` | `NOT NULL` | Master post caption or textual content. |
| `status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'DRAFT'` | Status: `DRAFT`, `PENDING_APPROVAL`, `SCHEDULED`, `PUBLISHED`, `FAILED`. |
| `scheduled_at` | `TIMESTAMPTZ` | `NULLABLE` | Scheduled target timestamp (UTC). |
| `published_at` | `TIMESTAMPTZ` | `NULLABLE` | Actual execution timestamp (UTC). |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Record creation timestamp. |

---

## 3. Reputation Tables

### Table: `reputation_reviews`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | Unique review record ID. |
| `tenant_id` | `UUID` | `NOT NULL, FK -> tenants(id)` | Tenant boundary key (Indexed, RLS). |
| `location_id` | `UUID` | `NOT NULL, FK -> locations(id)` | Associated business location. |
| `channel_provider` | `VARCHAR(50)` | `NOT NULL` | Source platform (`GBP`, `FACEBOOK`). |
| `external_review_id`| `VARCHAR(255)` | `NOT NULL` | Remote platform unique review ID. |
| `reviewer_name` | `VARCHAR(255)` | `NOT NULL` | Public reviewer display name. |
| `star_rating` | `INTEGER` | `NOT NULL, CHECK (1..5)` | Star rating awarded by customer. |
| `review_text` | `TEXT` | `NULLABLE` | Customer review commentary. |
| `sentiment_score` | `NUMERIC(3,2)` | `NULLABLE` | Calculated sentiment (-1.0 to +1.0). |
| `reply_status` | `VARCHAR(50)` | `NOT NULL, DEFAULT 'PENDING'`| Status: `PENDING`, `DRAFTED`, `REPLIED`, `IGNORED`. |

---

## 4. External Platform Integration Tables (`20261125_0007`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `integration_providers` | Global | 10-provider catalogue metadata, API versions, auth flows, sync interval policy (zero secrets). |
| `provider_capabilities` | Global | Per-provider capability contract distinguishing supported vs unsupported features. |
| `provider_oauth_configs` | Global | Environment OAuth endpoints and secret env-var references (zero secrets stored). |
| `webhook_routing_index` | Global Lookup | Non-secret `(provider_key, route_key)` -> `organization_id` resolver for signed webhook ingress. |
| `oauth_authorization_sessions` | Yes (`ENABLE + FORCE`) | Single-use hashed `state`, `nonce_hash`, AES-GCM encrypted PKCE `code_verifier`, short TTL. |
| `integration_connections` | Yes (`ENABLE + FORCE`) | Connection lifecycle, health check state, sync timestamps, and business/branch scope. |
| `integration_credentials` | Yes (`ENABLE + FORCE`) | Versioned AES-256-GCM ciphertext (`encrypted_access_token`, `encrypted_refresh_token`), `kms_key_ref`, rotation tracking. |
| `granted_scopes` | Yes (`ENABLE + FORCE`) | Explicit OAuth scopes authorized per connection. |
| `external_accounts` | Yes (`ENABLE + FORCE`) | Discovered external pages, locations, channels, ads accounts, WABAs, and GA4 properties. |
| `business_integration_mappings` | Yes (`ENABLE + FORCE`) | Active unique mapping from `ExternalAccount` to `Business` and optional `BusinessLocation`. |
| `webhook_subscriptions` | Yes (`ENABLE + FORCE`) | Registered tenant webhook endpoints (SSRF-validated) and encrypted signing secrets. |
| `webhook_events` | Yes (`ENABLE + FORCE`) | Deduplicated inbound webhook event ledger with retry count and `DEAD_LETTER` state. |
| `sync_jobs` | Yes (`ENABLE + FORCE`) | Asynchronous incremental/manual/webhook sync execution ledger. |
| `sync_checkpoints` | Yes (`ENABLE + FORCE`) | Cursor pagination checkpoints per connection and resource type. |
| `provider_rate_limit_states` | Yes (`ENABLE + FORCE`) | Per-tenant/connection rate-limit counters, `Retry-After` backoff, and circuit-breaker state. |
| `integration_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable redacted security and lifecycle audit trail. |

---

## 5. Google Business Profile (GBP) Tables (`20261125_0008`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `google_business_accounts` | Yes (`ENABLE + FORCE`) | Discovered GBP account groups (`PERSONAL`, `LOCATION_GROUP`) and roles linked to `integration_connections`. |
| `google_business_locations` | Yes (`ENABLE + FORCE`) | Normalized storefront snapshot, hours, categories, verification/VoiceOfMerchant flags, and `google_v4_location_path`. |
| `google_business_location_mappings` | Yes (`ENABLE + FORCE`) | Active unique mapping from `google_business_locations` to `businesses` / `business_locations` and `business_integration_mappings`. |
| `google_business_reviews` | Yes (`ENABLE + FORCE`) | Synced v4 customer reviews (`numeric_rating` CHECK 1..5), owner reply text/status, and timestamps. |
| `google_business_posts` | Yes (`ENABLE + FORCE`) | Local posts (`STANDARD`, `EVENT`, `OFFER`, `ALERT`), Celery schedule timestamps, publish state, and idempotency keys. |
| `google_business_media` | Yes (`ENABLE + FORCE`) | Verified SSRF-safe media URLs, optional Silo object keys, category associations, and Google media refs. |
| `google_business_sync_logs` | Yes (`ENABLE + FORCE`) | Per-location GBP discovery, diff import/push, review sync, post dispatch, and Pub/Sub webhook logs. |
| `meta_facebook_pages` | Yes (`ENABLE + FORCE`) | Discovered managed Facebook Pages with AES-256-GCM vaulted `page_access_token_encrypted`, Page tasks (`CREATE_CONTENT`, `MANAGE`, `MODERATE`), and linked IG IDs. |
| `meta_instagram_accounts` | Yes (`ENABLE + FORCE`) | Discovered Instagram Professional (`BUSINESS`/`MEDIA_CREATOR`) accounts, auth flow type, followers, and 24h `content_publishing_limit` quota tracking. |
| `meta_business_mappings` | Yes (`ENABLE + FORCE`) | Multi-tenant mapping linking Meta Pages / IG accounts to SocionAI Business/Branch hierarchies via deterministic `mapping_fingerprint`. |
| `meta_social_posts` | Yes (`ENABLE + FORCE`) | Unified single-platform or cross-platform social post intents with workflow states (`DRAFT`..`PUBLISHED`), scheduling, and org `idempotency_key`. |
| `meta_social_post_targets` | Yes (`ENABLE + FORCE`) | Per-destination FB Page or IG Container publishing state (`ig_container_id`, `ig_container_status`), external post ID, and isolated partial retries. |
| `meta_social_comments` | Yes (`ENABLE + FORCE`) | Normalized Facebook & Instagram comment moderation inbox tracking manual replies, `is_hidden`, and remote deletion state. |
| `meta_insight_snapshots` | Yes (`ENABLE + FORCE`) | Time-bucketed verified Insights snapshots (`views`, `reach`, `page_follows`, `page_views_total`, `page_post_engagements`). |
| `meta_sync_logs` | Yes (`ENABLE + FORCE`) | Audit and execution telemetry for Meta asset discovery, posts, comments, insights, and webhook ingestion. |

---

## 6. LinkedIn Professional & Organization Tables (`20261125_0010`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `linkedin_member_profiles` | Yes (`ENABLE + FORCE`) | Discovered LinkedIn OIDC member identities (`person_urn`, granted scopes, member sharing & analytics flags). |
| `linkedin_organizations` | Yes (`ENABLE + FORCE`) | Discovered Company Pages via `/rest/organizationAcls` with ACL role/state flags, follower totals, and quota sync intervals. |
| `linkedin_business_mappings` | Yes (`ENABLE + FORCE`) | Active mapping linking LinkedIn Organization Pages or Member Profiles to SocionAI Businesses & Branches. |
| `linkedin_posts` | Yes (`ENABLE + FORCE`) | Multi-format `/rest/posts` payloads (`TEXT`, `ARTICLE`, `IMAGE`, `MULTI_IMAGE`, `VIDEO`, `DOCUMENT`, `POLL`), uploaded asset URNs, SocionAI Celery scheduling, and idempotency keys. |
| `linkedin_comments` | Yes (`ENABLE + FORCE`) | Synced `/rest/socialActions/{urn}/comments`, reaction summaries, and manual operator moderation audit state. |
| `linkedin_analytics_snapshots` | Yes (`ENABLE + FORCE`) | Time-bound and rolling 12-month org share/follower/page metrics plus gated `r_member_postAnalytics` snapshots. |
| `linkedin_sync_logs` | Yes (`ENABLE + FORCE`) | Sync and webhook telemetry ledger recording processed item counts, rate-limit `429` windows, and sanitized errors. |

---

## 7. X (Twitter) API v2 Tables (`20261125_0011`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `x_accounts` | Yes (`ENABLE + FORCE`) | Connected X v2 accounts (`x_user_id`, `verified_type`, `is_premium`, `uses_byok`, `api_tier`, `sync_interval_seconds=1800`, follower/post counts, and `since_id` cursors). |
| `x_business_mappings` | Yes (`ENABLE + FORCE`) | Active mapping linking X accounts to SocionAI Businesses and optional Branches (`business_integration_mappings` link). |
| `x_media_assets` | Yes (`ENABLE + FORCE`) | Tracks direct S3 uploads, SSRF-safe media URLs, and native `/2/media/upload/{initialize,append,finalize}` state (`tweet_image`, `tweet_gif`, `tweet_video`). |
| `x_posts` | Yes (`ENABLE + FORCE`) | Single, media, reply, quote & multi-tweet thread campaigns with workflow state (`DRAFT`..`PARTIALLY_FAILED`..`PUBLISHED`..`DELETED`), Celery `scheduled_at`, and `idempotency_key`. |
| `x_post_threads` | Yes (`ENABLE + FORCE`) | Ordered segments for sequential X threads supporting exact checkpoint resume on partial mid-thread failures. |
| `x_mentions_and_replies` | Yes (`ENABLE + FORCE`) | Synced mentions & conversation items tracking human-initiated replies and manual like/repost flags. |
| `x_analytics_snapshots` | Yes (`ENABLE + FORCE`) | Time-series account and post snapshots storing public + 30-day author `non_public_metrics`/`organic_metrics` (`impressions`, link/profile clicks). |
| `x_search_monitors` | Yes (`ENABLE + FORCE`) | Saved 7-day `/2/tweets/search/recent` monitors enforcing daily FinOps read-budget caps and UTC reset tracking. |
| `x_sync_logs` | Yes (`ENABLE + FORCE`) | Sync telemetry tracking item counts, API calls, and estimated read units per account. |
| `youtube_channels` | Yes (`ENABLE + FORCE`) | Connected YouTube channels with separated Google OIDC identity (`google_account_sub`, `google_email`), custom handle, stats, and WebSub status. |
| `youtube_business_mappings` | Yes (`ENABLE + FORCE`) | Active channel-to-SocionAI-Business and optional Branch Location mappings linked to `business_integration_mappings`. |
| `youtube_upload_sessions` | Yes (`ENABLE + FORCE`) | Direct-to-S3 pre-sign & AES-256-GCM encrypted YouTube resumable upload URIs (`s3_key` redacted from APIs). |
| `youtube_videos` | Yes (`ENABLE + FORCE`) | Explicit 9-state YouTube video lifecycle (`DRAFT`..`PUBLISHED`/`FAILED`/`CANCELLED`), Shorts auto-flagging, `publishAt` vs SocionAI schedule & processing status. |
| `youtube_playlists` | Yes (`ENABLE + FORCE`) | Channel playlists (`playlists.list/insert/update`). |
| `youtube_playlist_items` | Yes (`ENABLE + FORCE`) | Ordered video memberships within YouTube playlists (`playlistItems`). |
| `youtube_comments` | Yes (`ENABLE + FORCE`) | Synchronized YouTube comment threads & replies, AI review-only suggestions (`ai_suggested_reply`), and owner moderation status. |
| `youtube_analytics_records` | Yes (`ENABLE + FORCE`) | YouTube Analytics API v2 channel & video metrics + `unavailable_metrics_json` classification. |
| `youtube_sync_checkpoints` | Yes (`ENABLE + FORCE`) | Per-channel WebSub/polling incremental synchronization checkpoints. |
| `youtube_sync_logs` | Yes (`ENABLE + FORCE`) | Daily Data API quota units & dedicated upload call telemetry per tenant/channel. |

## 8. Pinterest API v5 Tables (`20261125_0013`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `pinterest_accounts` | Yes (`ENABLE + FORCE`) | Connected Pinterest Business/creator accounts (`/v5/user_account`), access tier (`TRIAL`/`STANDARD`), follower/pin metrics, and 600s polling schedule. |
| `pinterest_business_mappings` | Yes (`ENABLE + FORCE`) | Active mapping linking Pinterest accounts to SocionAI Businesses and optional Branch Locations. |
| `pinterest_boards` | Yes (`ENABLE + FORCE`) | Synchronized and SocionAI-created Pinterest Boards (`PUBLIC`, `PROTECTED`, `SECRET`) with pin/follower counts and bookmark timestamps. |
| `pinterest_media_uploads` | Yes (`ENABLE + FORCE`) | Direct-to-S3 pre-signed staging & 3-step `/v5/media` video registration records (`s3_key` never exposed in API DTOs). |
| `pinterest_pins` | Yes (`ENABLE + FORCE`) | 8-state Pin publishing lifecycle (`DRAFT`..`PUBLISHED`/`FAILED`/`CANCELLED`), `image_url`/`image_base64`/`multiple_image_urls`/`video_id`, Trial restriction marker, Celery `scheduled_at`, and `idempotency_key`. |
| `pinterest_analytics_records` | Yes (`ENABLE + FORCE`) | Time-series Pinterest Business Account, Pin, and derived Board Rollup analytics within the 90-day API v5 window. |
| `pinterest_sync_checkpoints` | Yes (`ENABLE + FORCE`) | Per-account paginated `bookmark_token` checkpoints for boards and pins polling cycles. |
| `pinterest_sync_logs` | Yes (`ENABLE + FORCE`) | Rate-limit-category telemetry (`org_read`, `org_write`, `org_analytics`) and polling sync audit entries. |

## 9. WhatsApp Business Platform Tables (`20261125_0014`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `whatsapp_accounts` | Yes (`ENABLE + FORCE`) | Connected Meta WhatsApp Business Accounts (WABAs), Embedded Signup/System User method, Business Verification state, Portfolio messaging tier (`TIER_250`..`TIER_UNLIMITED`), and `subscribed_apps` status. |
| `whatsapp_phone_numbers` | Yes (`ENABLE + FORCE`) | Cloud API business phone numbers, E.164 display phone, quality rating (`GREEN`/`YELLOW`/`RED`), throughput MPS (`80`/`1000`/`20`), `/register` 14-day deadline, and `two_step_pin_configured` flag (never stores plaintext PIN). |
| `whatsapp_business_mappings` | Yes (`ENABLE + FORCE`) | Links connected WABAs & phone numbers to SocionAI `businesses` and optional `business_locations`. |
| `whatsapp_templates` | Yes (`ENABLE + FORCE`) | Meta message templates (`MARKETING`, `UTILITY`, `AUTHENTICATION`), component schemas, variable placeholders, and async approval status (`PENDING`/`APPROVED`/`REJECTED`/`PAUSED`/`DISABLED`). |
| `whatsapp_contacts` | Yes (`ENABLE + FORCE`) | Customer E.164 / `wa_id` directory storing explicit opt-in consent metadata, automated `STOP` opt-out timestamps, and `131049` 24-hour marketing cooldowns. |
| `whatsapp_conversations` | Yes (`ENABLE + FORCE`) | Team inbox threads per `(whatsapp_phone_db_id, contact_db_id)` tracking `window_expires_at` (24h CSW), `free_entry_point_expires_at` (72h CTWA), assignment, and unread counter. |
| `whatsapp_media_assets` | Yes (`ENABLE + FORCE`) | Direct-to-S3 pre-signed media staging records uploaded to Cloud API `/{phone_number_id}/media` (`s3_key` never exposed in API DTOs). |
| `whatsapp_campaigns` | Yes (`ENABLE + FORCE`) | Scheduled & immediate consent-gated template broadcast campaigns with opt-out skip and `131049` suppression counters. |
| `whatsapp_messages` | Yes (`ENABLE + FORCE`) | Inbound/outbound message audit ledger, `wa_message_id`, delivery states (`QUEUED`..`READ`/`FAILED`/`SUPPRESSED`), per-message pricing category, estimated/billed USD cost, and Meta error codes. |
| `whatsapp_campaign_recipients` | Yes (`ENABLE + FORCE`) | Per-contact campaign delivery tracking and `131049` suppression / `SKIPPED_OPT_OUT` states. |
| `whatsapp_wallet_accounts` | Yes (`ENABLE + FORCE`) | Tenant prepaid USD wallet tracking available & two-phase reserved balance with low-balance auto-pause control. |
| `whatsapp_wallet_transactions` | Yes (`ENABLE + FORCE`) | Immutable ledger of prepaid `TOPUP`, `RESERVE`, `SETTLE`, `RELEASE`, and `REFUND_131049` transactions. |
| `whatsapp_analytics_records` | Yes (`ENABLE + FORCE`) | Per-delivered-message `pricing_analytics` daily volume & cost breakdown by category and country (replaces deprecated `conversation_analytics`). |
| `whatsapp_sync_logs` | Yes (`ENABLE + FORCE`) | Webhook, template sync, discovery, and `pricing_analytics` execution logs. |
| `whatsapp_notifications` | Yes (`ENABLE + FORCE`) | Operator alerts for inbound leads, expiring 24h CSWs, `131049`/delivery failures, template rejections, quality drops, and low wallet balance. |

## 10. Google Ads API v26 Tables (`20261125_0015`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `google_ads_accounts` | Yes (`ENABLE + FORCE`) | Connected customer & MCC manager accounts, `login_customer_id`, currency, timezone, test/prod indicator, Cloud Project access tier, and sync schedule. |
| `google_ads_business_mappings` | Yes (`ENABLE + FORCE`) | Binds Google Ads customer accounts to SocionAI `businesses` and optional `business_locations`, with optional daily budget cap override (`max_daily_budget_micros`). |
| `google_ads_budgets` | Yes (`ENABLE + FORCE`) | Google Ads `CampaignBudget` definitions storing exact `amount_micros`, currency, delivery method, and shared budget metadata. |
| `google_ads_campaigns` | Yes (`ENABLE + FORCE`) | Google Ads campaigns (`SEARCH`, `DISPLAY`, `SHOPPING`, `VIDEO`, `PERFORMANCE_MAX`, `DEMAND_GEN`), SocionAI approval status, `contains_eu_political_advertising`, bidding strategy, dates, targeting JSON, and spend confirmation timestamps. |
| `google_ads_ad_groups` | Yes (`ENABLE + FORCE`) | Campaign ad groups (or PMax AssetGroup metadata), ad group type compatibility, status, and default CPC/CPM micros. |
| `google_ads_ads` | Yes (`ENABLE + FORCE`) | Responsive Search, Display, and Video ads storing headlines, descriptions, paths, SSRF-validated final URLs, and honest Google `policy_approval_status` (`PENDING_REVIEW`, `APPROVED`, `DISAPPROVED`). |
| `google_ads_keywords` | Yes (`ENABLE + FORCE`) | Positive Search keywords (`EXACT`/`PHRASE`/`BROAD`) and negative keywords across Search/Display/Shopping/Video campaigns. |
| `google_ads_conversion_actions` | Yes (`ENABLE + FORCE`) | Read-only synced `conversion_action` metadata (`category`, `type`, `status`, `counting_type`, attribution model) and tag prerequisites. |
| `google_ads_performance_records` | Yes (`ENABLE + FORCE`) | Currency-scoped GAQL performance time-series (`ACCOUNT`/`CAMPAIGN`/`AD_GROUP`/`AD`/`KEYWORD` levels) with exact `cost_micros`, impressions, clicks, conversions, and conversion values. |
| `google_ads_sync_checkpoints` | Yes (`ENABLE + FORCE`) | Incremental GAQL cursor/date checkpoints (`last_synced_date`, `next_page_token`, operation usage) per customer account and sync scope. |

## 11. Google Analytics 4 (GA4) Tables (`20261125_0016`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `google_analytics_accounts` | Yes (`ENABLE + FORCE`) | Connected Google Analytics accounts discovered via Admin API `accountSummaries.list`. |
| `google_analytics_properties` | Yes (`ENABLE + FORCE`) | GA4 properties with currency, timezone, industry category, e-commerce detection, Google Signals status, custom dimensions/metrics, key events, `googleAdsLinks`, and freshness lag metadata. |
| `google_analytics_business_mappings` | Yes (`ENABLE + FORCE`) | Links GA4 properties to SocionAI `businesses`, optional `business_locations`, website URLs, and app identifiers. |
| `google_analytics_data_streams` | Yes (`ENABLE + FORCE`) | Discovered Web (`G-...` Measurement ID), iOS, and Android data streams for each GA4 property. |
| `google_analytics_report_definitions` | Yes (`ENABLE + FORCE`) | Compatibility-verified saved custom/scheduled GA4 report templates with filters, orderings, and row limits. |
| `google_analytics_report_executions` | Yes (`ENABLE + FORCE`) | Execution audit & token quota ledger (`core_tokens_consumed`, `realtime_tokens_consumed`, `subject_to_thresholding`, `is_sampled`, freshness). |
| `google_analytics_metric_records` | Yes (`ENABLE + FORCE`) | Idempotent normalized GA4 fact rows preserving provider, property, business/branch, metric name/value, dimensions, currency, period, retrieval timestamp, and freshness. |
| `google_analytics_sync_checkpoints` | Yes (`ENABLE + FORCE`) | Quota-aware per-property synchronization state and retry backoff cursor (`METADATA`/`HISTORICAL`). |

## 12. AI Creative Studio Tables (`20261125_0017`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `ai_providers` | Global | Platform AI vendor registry (`gemini`, `openai`, `anthropic`, `stability`, `replicate`), capability flags, timeouts & health status. |
| `ai_models` | Global | Registered text/JSON/image/video models, context/output limits, supported aspect ratios/resolutions & nullable verified pricing flags. |
| `ai_model_capabilities` | Global | Fine-grained per-model capability capability keys and constraints. |
| `ai_system_prompt_templates` | Global | Built-in SocionAI prompt defaults whose `system_instructions` remain strictly server-side only. |
| `ai_provider_configurations` | Yes (`ENABLE + FORCE`) | Organization AES-256-GCM encrypted vendor API keys, masked previews, SSRF-validated custom URLs, timeouts & retry policies. |
| `ai_prompt_templates` | Yes (`ENABLE + FORCE`) | Tenant custom reusable prompt definitions linked optionally to a business. |
| `ai_prompt_template_versions` | Yes (`ENABLE + FORCE`) | Immutable version snapshots storing encrypted custom system instructions & user instruction templates. |
| `ai_brand_voice_profiles` | Yes (`ENABLE + FORCE`) | Business/Branch voice presets, preferred languages, approved/restricted terminology, claims & CTAs. |
| `ai_content_folders` | Yes (`ENABLE + FORCE`) | Hierarchical folders organizing saved Creative Studio drafts. |
| `ai_content_jobs` | Yes (`ENABLE + FORCE`) | Sync/async Celery `ai_gen` job telemetry, failover trail, idempotency keys & quota reservation refs. |
| `ai_generated_contents` | Yes (`ENABLE + FORCE`) | Saved draft library entries (`status='DRAFT'`, `human_review_required=true`), guardrail warnings & flagged claims. |
| `ai_content_versions` | Yes (`ENABLE + FORCE`) | Immutable audit & rollback snapshots created on every generation, manual edit, refinement & restore. |
| `ai_generated_media_assets` | Yes (`ENABLE + FORCE`) | S3/MinIO object keys, C2PA-style provenance metadata, dimensions & optional `BusinessBrandAsset` links. |
| `ai_usage_records` | Yes (`ENABLE + FORCE`) | FinOps consumption ledger tracking exact prompt/completion tokens, images, video seconds & optional verified USD cost. |
| `ai_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable tenant audit trail for provider key changes, prompt updates, generations & guardrails. |

## 13. Content Calendar & Publishing Scheduler Tables (`20261125_0018`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `publishing_media_assets` | Yes (`ENABLE + FORCE`) | S3-staged or AI Creative Studio imported images/videos/documents (`s3_key` never exposed raw; linked to `media_ref_token` and quota reservation). |
| `content_schedules` | Yes (`ENABLE + FORCE`) | Master omnichannel schedule entity storing canonical base copy, IANA `timezone`, UTC timestamp, DST warnings, AI draft link, category/campaign tags & rolled-up `aggregate_status`. |
| `publishing_targets` | Yes (`ENABLE + FORCE`) | Independent per-account publishing job storing platform variant overrides, external post ID/URL, retry state (`attempt_count`, `next_retry_at`), and `ambiguous_provider_state`. |
| `publishing_attempts` | Yes (`ENABLE + FORCE`) | Immutable per-attempt execution telemetry & reconciliation ledger (`RUNNING`, `SUCCEEDED`, `FAILED`, `RETRY_SCHEDULED`, `RECONCILED_PUBLISHED`). |
| `publishing_notifications` | Yes (`ENABLE + FORCE`) | Deduplicated tenant alerts (`uq_pub_notif_org_dedup`) for published/partial/failed dispatches & `ACCOUNT_REAUTH_REQUIRED` notices. |
| `publishing_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable audit trail for schedule creation, rescheduling, duplication, pause/resume, cancellation, worker dispatch, and crash recovery. |

## 14. Unified Social Inbox & Engagement Tables (`20261125_0020`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `inbox_contacts` | Yes (`ENABLE + FORCE`) | Normalized per-platform customer identities with conservative verified manual/phone cross-channel linking and lead scoring. |
| `inbox_sla_policies` | Yes (`ENABLE + FORCE`) | Business/Branch/Platform response & resolution SLA targets with business-hours and holiday calendar flags. |
| `inbox_conversations` | Yes (`ENABLE + FORCE`) | Unified thread state (`platform`, `interaction_type`, assignment, triage status, SLA deadlines, 24h messaging window expiry, review rating). |
| `inbox_items` | Yes (`ENABLE + FORCE`) | Idempotent normalized messages, comments, and reviews with monotonic `occurred_at` guard, `idempotency_key`, and delivery failure tracking. |
| `inbox_labels` | Yes (`ENABLE + FORCE`) | Tenant/Business workflow tags (`VIP`, `Complaint`, `Lead`, etc.). |
| `inbox_conversation_labels` | Yes (`ENABLE + FORCE`) | Many-to-many conversation-to-label association links with actor audit metadata. |
| `inbox_internal_notes` | Yes (`ENABLE + FORCE`) | Strictly internal team collaboration notes and `@mention` references (`is_internal=True`, never transmitted externally). |
| `inbox_assignment_history` | Yes (`ENABLE + FORCE`) | Chronological log of user/team conversation assignments and transfers. |
| `inbox_saved_views` | Yes (`ENABLE + FORCE`) | Shared and personal inbox triage filter presets. |
| `inbox_saved_replies` | Yes (`ENABLE + FORCE`) | Reusable platform-scoped saved response templates with shortcut triggers and usage counters. |
| `inbox_ai_drafts` | Yes (`ENABLE + FORCE`) | Human-reviewable AI reply drafts, thread summaries, translations, and lead classifications (`DRAFT_READY`; never auto-sent). |
| `inbox_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable tenant audit trail across inbox syncs, replies, moderation actions, assignments, notes, SLA alerts, and identity links. |

## 15. Platform Control Center, Release Governance & Support Tables (`20261125_0021`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `platform_environments` | Global | Canonical `DEV` / `QA` / `PROD` configuration descriptors, DB/Redis/S3 identifiers, current pinned version/SHA & deployment locks. |
| `platform_releases` | Global | Immutable-SHA release manifests paired with automated Change Impact Analysis modules, apps, migrations, risk level & rollback plan. |
| `release_promotion_requests` | Global | `DEV -> QA -> PROD` promotion tickets tracking QA test gates, pre-deploy backup verification, and dual-approval status. |
| `release_approvals` | Global | Immutable approver audit decisions (`APPROVED` / `REJECTED` / `REQUESTED_CHANGES`) and validation checklists per promotion request. |
| `platform_backup_records` | Global | PostgreSQL backup snapshot metadata (`checksum_sha256`, `alembic_revision`, `VERIFIED`/`RESTORED`) gating PROD schema deploys & DR. |
| `platform_deployments` | Global | Full deployment & rollback execution history across DEV, QA, and PROD including GitHub Actions dispatch URLs and step logs. |
| `platform_test_runs` | Global | Recorded automated & regression suite executions (`PASSED`/`FAILED`, test counts, duration, report paths) gating environment promotion. |
| `platform_monitoring_alerts` | Global | Platform operations alerts across DB/Redis health, queues, publish failures, webhooks & SLA breaches (`OPEN`/`ACKNOWLEDGED`/`RESOLVED`). |
| `platform_feature_flags` | Global | Environment-scoped rollout feature flags unique per `(flag_key, environment_key)`. |
| `platform_support_tickets` | Yes (`ENABLE + FORCE`) | Multi-tenant customer support & diagnostic cases (`ticket_number`, diagnostics JSONB, priority, status, resolution notes). |
| `platform_ops_audit_logs` | Global | Immutable platform operations & release audit trail capturing actor role, action, resource & JSON details. |

## 16. Campaign Management & Email OTP Tables (`20261129_0022`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `email_otp_challenges` | Global | Single-use, attempt-capped salted HMAC-SHA256 OTP verification & password-reset challenges (`otp_hash` only). |
| `email_delivery_logs` | Global | Sanitized transactional email & OTP delivery telemetry (`provider_key`, `delivery_status`, redacted metadata). |
| `campaigns` | Yes (`ENABLE + FORCE`) | Master omnichannel campaign entity (`11` lifecycle states, `12` objectives, KPIs, tags, wizard state, idempotency). |
| `campaign_channels` | Yes (`ENABLE + FORCE`) | Channel bindings across social, GBP, WhatsApp, Google Ads & GA4 with verified capability statuses. |
| `campaign_asset_links` | Yes (`ENABLE + FORCE`) | Attaches AI Creative Studio copy/media, publishing media & `ContentSchedule` posts to campaigns. |
| `campaign_audience_segments` | Yes (`ENABLE + FORCE`) | Reusable consent-filtered audience segments evaluating `InboxContact` & `WhatsAppContact` opt-in/suppression counts. |
| `campaign_audience_links` | Yes (`ENABLE + FORCE`) | Many-to-many campaign audience inclusions/exclusions with reach snapshots. |
| `campaign_budgets` | Yes (`ENABLE + FORCE`) | Planned vs approved vs actual spend ledger with 80%/100% deduplicated alert timestamps. |
| `campaign_budget_allocations` | Yes (`ENABLE + FORCE`) | Channel-level budget split, daily caps & channel spend tracking. |
| `campaign_utm_configs` | Yes (`ENABLE + FORCE`) | Validated HTTP/HTTPS UTM attribution URLs attached to campaigns. |
| `campaign_metric_snapshots` | Yes (`ENABLE + FORCE`) | Daily channel attribution snapshots across impressions, clicks, leads, conversions, spend & revenue. |
| `campaign_status_history` | Yes (`ENABLE + FORCE`) | Immutable audit trail of all campaign lifecycle state transitions. |
| `campaign_tasks` | Yes (`ENABLE + FORCE`) | Team launch checklist tasks assigned per campaign. |
| `campaign_comments` | Yes (`ENABLE + FORCE`) | Internal team collaboration comments scoped cleanly under campaign RLS. |
| `campaign_activities` | Yes (`ENABLE + FORCE`) | Chronological campaign collaboration and orchestration activity feed. |


## 17. Invoice reference generation during audit stabilization

`invoices.invoice_number` remains a globally unique, indexed `VARCHAR(50)`. New
values follow `INV-{UTC year}-{full UUID4 hex}` (41 characters), generated without
querying another tenant. Existing numbers are preserved. This changes generation
behavior without a schema migration; see
[ADR-0020](../adr/0020-tenant-independent-invoice-identifiers.md).


## Marketing Automation

| Table | Owned records and important fields |
| --- | --- |
| domain_events | Transactional facts: event key/type, business, root event, depth, scalar payload, dispatch time |
| automation_workflows | Editable draft, business, activating actor, status, draft/active revisions and next due time |
| automation_versions | Immutable published graph, workflow revision and publisher |
| automation_runs | Version/event/actor, cursor, status, due time, private claim lease, completion and safe failure code |
| automation_steps | Stable run/node identity, type, attempts, safe output/failure, start/end times |
| automation_commands | Tenant/actor/request-bound idempotency receipts |

All six tables include `organization_id`, matching `tenant_id`, UUID primary key
and UTC creation/update times. Runtime and reporting contracts omit private leases.
`AUTOMATION_STEP` is an additional target of the existing approval engine; it uses
that engine's reviewer, decision and audit records.

## 18. Consolidated Analytics, BI & Reporting Tables (`20261202_0025`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `analytics_metric_definitions` | Global | Normalized cross-platform KPI catalog (`unit`, `aggregation_type`, `supported_providers_json`, financial/advertising flags). |
| `bi_report_templates` | Global | 8 curated system BI report templates (`monthly_marketing_performance`, `gbp_local_performance`, etc.). |
| `analytics_daily_rollups` | Yes (`ENABLE + FORCE`) | Timezone-aware, currency-safe daily metric rollups (`uq_analytics_rollup_idempotent`) storing numerator/denominator for ratios and availability status. |
| `analytics_sync_runs` | Yes (`ENABLE + FORCE`) | Per-provider sync job history, processed counts, rate-limit remaining, freshness lag seconds, and sanitized errors. |
| `analytics_settings` | Yes (`ENABLE + FORCE`) | Tenant opt-in/out for AI Insights (`ai_insights_enabled`), default IANA timezone, and currency. |
| `bi_report_definitions` | Yes (`ENABLE + FORCE`) | Saved custom report builder configurations (data sources, metrics, filters, ordered sections). |
| `bi_scheduled_reports` | Yes (`ENABLE + FORCE`) | Recurring BI report delivery schedules (`DAILY`, `WEEKLY`, `MONTHLY`, `CUSTOM`) with `next_run_at` & idempotency token. |
| `bi_report_recipients` | Yes (`ENABLE + FORCE`) | Verified internal member and explicitly authorized external recipients for scheduled report emails. |
| `bi_report_executions` | Yes (`ENABLE + FORCE`) | Export execution audit and private S3 artifact metadata (`export_format`, `s3_key`, `checksum_sha256`, bytes). |
| `analytics_ai_insights` | Yes (`ENABLE + FORCE`) | Grounded AI insights storing reporting period, supporting metrics JSON, facts vs recommendations, and prompt/completion token counts. |
| `analytics_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable tenant audit trail covering report creation, export, schedule execution, settings, and AI generation. |
| `seo_settings` | Yes (`ENABLE + FORCE`) | Per-tenant crawler safety bounds (`default_max_crawl_pages`, depth, rate RPS, timeout), GSC sync & AI optimization toggles. |
| `seo_projects` | Yes (`ENABLE + FORCE`) | SEO workspace containers scoped to organization and business. |
| `seo_websites` | Yes (`ENABLE + FORCE`) | Registered website properties with preferred domain mode, verification status, and latest heuristic score. |
| `seo_website_locations` | Yes (`ENABLE + FORCE`) | Many-to-many links between `seo_websites` and `business_locations`. |
| `seo_domains` / `seo_domain_verifications` | Yes (`ENABLE + FORCE`) | Managed hostnames and high-entropy `DNS_TXT`/`HTML_FILE`/`HTML_META` ownership challenges & results. |
| `seo_audit_schedules` / `seo_audit_jobs` / `seo_audit_execution_logs` | Yes (`ENABLE + FORCE`) | Automated crawl schedules, SSRF-checked audit runs (`QUEUED`/`RUNNING`/`COMPLETED`/`FAILED`), and crawler execution logs. |
| `seo_page_snapshots` / `seo_audit_results` / `seo_issues` | Yes (`ENABLE + FORCE`) | Crawled page metadata snapshots, heuristic category scores, and severity-ranked technical/on-page/schema/UX issues. |
| `seo_keyword_groups` / `seo_keywords` / `seo_keyword_observations` | Yes (`ENABLE + FORCE`) | Intent-categorized tracked keywords and dated observations with explicit provenance (`MEASURED`/`ESTIMATED`/`UNAVAILABLE`). |
| `seo_competitor_domains` / `seo_competitor_snapshots` | Yes (`ENABLE + FORCE`) | Competitor domains and SSRF-validated public HTML metadata snapshots. |
| `seo_backlink_providers` / `seo_backlink_observations` | Yes (`ENABLE + FORCE`) | AES-256-GCM encrypted external backlink provider credentials and synchronized referring domain/backlink observations. |
| `seo_social_optimization_reports` | Yes (`ENABLE + FORCE`) | Platform-specific SMO completeness, bio/caption/hashtag/link readiness scores across 6 networks. |
| `seo_recommendations` / `seo_recommendation_history` / `seo_audit_logs` | Yes (`ENABLE + FORCE`) | Deduplicated SEO/SMO recommendations, lifecycle transitions (`OPEN`/`IN_PROGRESS`/`RESOLVED`/`DISMISSED`), and audit trail. |

## 19. Enterprise CRM & Customer Lifecycle Tables (`20261202_0026`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `crm_settings` | Yes (`ENABLE + FORCE`) | Per-tenant CRM behavior defaults (auto-create contact/lead toggles, manual merge confirmation, AI capability flags, inactivity threshold days, import limits). |
| `crm_lifecycle_stages` / `crm_lifecycle_history` | Yes (`ENABLE + FORCE`) | Configurable 11-stage customer lifecycle definitions and immutable transition audit history. |
| `crm_tags` / `crm_custom_fields` | Yes (`ENABLE + FORCE`) | Tenant tag vocabulary and typed custom field schemas across contact, company, lead, and opportunity records. |
| `crm_companies` | Yes (`ENABLE + FORCE`) | B2B company/account profiles linked to businesses, locations, and owners. |
| `crm_contacts` / `crm_contact_tags` | Yes (`ENABLE + FORCE`) | Centralized contact/customer directory (normalized E.164 phone, lowercase email, Inbox/WhatsApp cross-links, lifecycle stage, consent & do-not-contact flags). |
| `crm_consent_records` | Yes (`ENABLE + FORCE`) | Per-channel (`EMAIL`/`WHATSAPP`/`SMS`/`SOCIAL`/`PHONE`/`MARKETING`) opt-in/opt-out/revoked consent ledger with lawful basis and proof references. |
| `crm_lead_sources` / `crm_lead_assignment_rules` / `crm_scoring_rules` | Yes (`ENABLE + FORCE`) | Lead channel registries, round-robin/rule assignment configurations, and additive deterministic scoring criteria. |
| `crm_leads` | Yes (`ENABLE + FORCE`) | Captured leads with status, deterministic score + breakdown JSON, AI prediction explanation + human-review timestamp, and conversion pointers. |
| `crm_pipelines` / `crm_pipeline_stages` | Yes (`ENABLE + FORCE`) | Configurable multi-pipeline definitions and ordered stages (`OPEN`/`WON`/`LOST`, default win probability). |
| `crm_opportunities` / `crm_opportunity_products` / `crm_opportunity_stage_history` | Yes (`ENABLE + FORCE`) | Sales opportunities, line items, amount/probability tracking, campaign attribution ID, and immutable stage/value transition logs. |
| `crm_activities` | Yes (`ENABLE + FORCE`) | Unified tasks, calls, meetings, follow-ups, notes, and reminders with due/overdue notification timestamps and Google Calendar connector status. |
| `crm_segments` / `crm_segment_membership_history` | Yes (`ENABLE + FORCE`) | Dynamic query-driven and static customer segments with membership counts and calculation snapshots. |
| `crm_merge_history` | Yes (`ENABLE + FORCE`) | Operator-confirmed contact deduplication merge log retaining merged field provenance. |
| `crm_communication_logs` | Yes (`ENABLE + FORCE`) | Consent-gated 1:1 Email/WhatsApp outbound records with delivery status and template/approval references. |
| `crm_import_jobs` / `crm_export_jobs` | Yes (`ENABLE + FORCE`) | Previewed CSV/XLSX bulk import jobs and private S3-backed CRM export executions with SHA-256 checksums. |
| `crm_audit_logs` | Yes (`ENABLE + FORCE`) | Immutable CRM operational audit log (PII redaction never exposes raw contact secrets in admin views). |

## 20. Platform Service & OAuth Vault (`20261215_0030`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `platform_service_configs` | Global | Platform-wide OAuth App credentials, SMTP gateway settings, Billing/Webhook keys, tier flags (`meta_lead_ads_approved`), masked hints, test telemetry, and AES-256-GCM encrypted secrets. |
