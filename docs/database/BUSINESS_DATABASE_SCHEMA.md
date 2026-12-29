# Business Management Database Schema & Entity Dictionary

> **Target Engine:** PostgreSQL 16  
> **ORM Framework:** SQLAlchemy 2.0 (Full Async `asyncpg`)  
> **Migration Revisions:** `20261125_0004_business_profile_branch_schema`, `20261125_0006_business_audit_and_rls`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Schema Overview

The business management subsystem comprises 16 tables partitioned cleanly under `organizations.id` (`organization_id`) with UUID v4 primary keys, timezone-aware UTC audit timestamps (`TIMESTAMPTZ`), soft-delete flags where appropriate, coordinate check constraints, and PostgreSQL Row-Level Security (RLS) policies on `businesses`, `business_locations`, and `business_audit_logs`.

```mermaid
erDiagram
    organizations ||--o{ businesses : "owns"
    business_categories ||--o{ businesses : "classifies"
    business_industries ||--o{ businesses : "segments"
    businesses ||--o{ business_locations : "operates"
    businesses ||--|| business_brand_profiles : "styles"
    businesses ||--o{ business_brand_assets : "stores"
    businesses ||--o{ business_product_categories : "organizes"
    businesses ||--o{ business_product_services : "offers"
    businesses ||--o{ business_member_assignments : "authorizes"
    businesses ||--o{ business_verification_requests : "submits"
    businesses ||--o{ business_verification_history : "audits"
    businesses ||--o{ business_integration_placeholders : "prepares"
    businesses ||--o{ business_audit_logs : "records"
    business_locations ||--o{ business_operating_hours : "schedules"
    business_locations ||--o{ business_special_hours : "overrides"
    business_locations ||--o{ branch_product_overrides : "customizes"
    business_product_services ||--o{ branch_product_overrides : "overridden at"
```

---

## 2. Core Tables Summary

| Table | Purpose | Key Constraints & Indexes |
| :--- | :--- | :--- |
| `business_categories` | Hierarchical category taxonomy (`parent_id`) | `UNIQUE (slug)`, index on `parent_id` |
| `business_industries` | Sector classification codes | `UNIQUE (code)` |
| `businesses` | Brand & commercial profile entity | FK `organization_id`, `category_id`, `industry_id`; **RLS enabled** |
| `business_locations` | Multi-location physical/virtual branches | Check `[-90, 90]` lat & `[-180, 180]` lon; composite geo index; **RLS enabled** |
| `business_operating_hours` | Weekly weekday & split-shift periods | Check `0 <= day_of_week <= 6`, FK `location_id` |
| `business_special_hours` | Date-specific holidays & temporary closures | FK `location_id`, index on `specific_date` |
| `business_product_categories` | Catalogue group taxonomy | FK `business_id` |
| `business_product_services` | Products and services items (`NUMERIC(12, 2)`) | FK `business_id`, `category_id` |
| `branch_product_overrides` | Branch price & availability overrides | `UNIQUE (location_id, product_id)` |
| `business_brand_profiles` | Customer branding, palette, fonts, voice | `UNIQUE (business_id)` |
| `business_brand_assets` | Customer logo/banner asset metadata | FK `business_id` |
| `business_member_assignments` | Business- and branch-scoped RBAC roles | `UNIQUE (business_id, location_id, user_id)` |
| `business_verification_requests` | Internal SocionAI verification submissions | FK `business_id`, `submitted_by_id`, `reviewed_by_id` |
| `business_verification_history` | Immutable verification state log | FK `business_id` |
| `business_integration_placeholders` | External platform readiness (no plaintext secrets) | `UNIQUE (business_id, location_id, platform)` |
| `business_audit_logs` | Immutable business mutation audit trail | FK `organization_id`, `business_id`; **RLS enabled** |
