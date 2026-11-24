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
