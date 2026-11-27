# Database Design & Schema Architecture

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
