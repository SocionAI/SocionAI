# Multi-Tenancy Architecture Specification

**Document ID:** `ARCH-TEN-001`  
**Classification:** Core Tenancy & Data Isolation Blueprint  
**Tenancy Model:** Multi-Tenancy Architecture — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox  

---

## 1. Five-Tier Organizational Model

The platform structures relationships using a 5-tier hierarchical entity model:

```mermaid
erDiagram
    TENANT ||--o{ ORGANIZATION : contains
    ORGANIZATION ||--o{ BUSINESS : manages
    BUSINESS ||--o{ LOCATION : contains
    LOCATION ||--o{ CHANNEL_ACCOUNT : binds

    TENANT {
        uuid id PK
        string name
        string slug UK
        string tier
        string environment_mode
        boolean is_active
        timestamp created_at
    }

    ORGANIZATION {
        uuid id PK
        uuid tenant_id FK
        string name
        string org_type
    }

    BUSINESS {
        uuid id PK
        uuid tenant_id FK
        uuid organization_id FK
        string name
        string brand_voice
        jsonb industry_attributes
    }

    LOCATION {
        uuid id PK
        uuid tenant_id FK
        uuid business_id FK
        string name
        string timezone
        string address_country
        jsonb coordinates
    }

    CHANNEL_ACCOUNT {
        uuid id PK
        uuid tenant_id FK
        uuid location_id FK
        string channel_provider
        string external_account_id
        string status
    }
```

---

## 2. Row-Level Security (RLS) Implementation

PostgreSQL Row-Level Security (RLS) provides a database defense for
organization-scoped records. Policies use the organization column for the
specific table and the transaction-local `app.current_organization_id` setting.
The application must connect with a role that cannot bypass RLS.

### Step 1: Database Table Policy Definition
```sql
-- Example for a table with an organization_id column
ALTER TABLE organization_audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_audit_logs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_policy ON organization_audit_logs
    FOR ALL
    USING (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid);
```

### Step 2: FastAPI Middleware Context Propagation
After authorization, `bind_organization_context` in `app/core/database.py`
sets the verified organization UUID using transaction-local `set_config`.
The session restores this scope when a new transaction begins and clears it
on close, reset or invalidation. A raw request header cannot establish scope.

---

## 3. Environment Modes & Tenant Scoping

### Mode 1: Internal Enterprise Mode
- Dedicated corporate deployment locked to a single master `Tenant`.
- Sub-tenancy represents regional branches, corporate divisions, or brand portfolios.
- Single Sign-On (SAML/Okta) mapped directly to role assignments.

### Mode 2: Commercial Multi-Tenant SaaS
- Multiple independent subscribing organizations share the database cluster.
- RLS enforces row access using the authorized organization context.
- Automated subscription entitlement checks enforce location limits and AI token caps.

### Mode 3: Demo / Sandbox Mode
- Ephemeral sandbox accounts populated with synthetic locations, reviews, and posts.
- All channel adapters operate in Mock Mode; zero external API requests.
