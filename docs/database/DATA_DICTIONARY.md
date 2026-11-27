# Data Dictionary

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
| `meta_business_mappings` | Yes (`ENABLE + FORCE`) | Multi-tenant mapping linking Meta Pages / IG accounts to DAMCO Business/Branch hierarchies via deterministic `mapping_fingerprint`. |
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
| `linkedin_business_mappings` | Yes (`ENABLE + FORCE`) | Active mapping linking LinkedIn Organization Pages or Member Profiles to DAMCO Businesses & Branches. |
| `linkedin_posts` | Yes (`ENABLE + FORCE`) | Multi-format `/rest/posts` payloads (`TEXT`, `ARTICLE`, `IMAGE`, `MULTI_IMAGE`, `VIDEO`, `DOCUMENT`, `POLL`), uploaded asset URNs, DAMCO Celery scheduling, and idempotency keys. |
| `linkedin_comments` | Yes (`ENABLE + FORCE`) | Synced `/rest/socialActions/{urn}/comments`, reaction summaries, and manual operator moderation audit state. |
| `linkedin_analytics_snapshots` | Yes (`ENABLE + FORCE`) | Time-bound and rolling 12-month org share/follower/page metrics plus gated `r_member_postAnalytics` snapshots. |
| `linkedin_sync_logs` | Yes (`ENABLE + FORCE`) | Sync and webhook telemetry ledger recording processed item counts, rate-limit `429` windows, and sanitized errors. |

---

## 7. X (Twitter) API v2 Tables (`20261125_0011`)

| Table Name | Tenant RLS (`organization_id`) | Purpose |
| :--- | :---: | :--- |
| `x_accounts` | Yes (`ENABLE + FORCE`) | Connected X v2 accounts (`x_user_id`, `verified_type`, `is_premium`, `uses_byok`, `api_tier`, `sync_interval_seconds=1800`, follower/post counts, and `since_id` cursors). |
| `x_business_mappings` | Yes (`ENABLE + FORCE`) | Active mapping linking X accounts to DAMCO Businesses and optional Branches (`business_integration_mappings` link). |
| `x_media_assets` | Yes (`ENABLE + FORCE`) | Tracks direct S3 uploads, SSRF-safe media URLs, and native `/2/media/upload/{initialize,append,finalize}` state (`tweet_image`, `tweet_gif`, `tweet_video`). |
| `x_posts` | Yes (`ENABLE + FORCE`) | Single, media, reply, quote & multi-tweet thread campaigns with workflow state (`DRAFT`..`PARTIALLY_FAILED`..`PUBLISHED`..`DELETED`), Celery `scheduled_at`, and `idempotency_key`. |
| `x_post_threads` | Yes (`ENABLE + FORCE`) | Ordered segments for sequential X threads supporting exact checkpoint resume on partial mid-thread failures. |
| `x_mentions_and_replies` | Yes (`ENABLE + FORCE`) | Synced mentions & conversation items tracking human-initiated replies and manual like/repost flags. |
| `x_analytics_snapshots` | Yes (`ENABLE + FORCE`) | Time-series account and post snapshots storing public + 30-day author `non_public_metrics`/`organic_metrics` (`impressions`, link/profile clicks). |
| `x_search_monitors` | Yes (`ENABLE + FORCE`) | Saved 7-day `/2/tweets/search/recent` monitors enforcing daily FinOps read-budget caps and UTC reset tracking. |
| `x_sync_logs` | Yes (`ENABLE + FORCE`) | Sync telemetry tracking item counts, API calls, and estimated read units per account. |
