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

To ensure non-negotiable data isolation across tenants, the platform relies on **PostgreSQL Row-Level Security (RLS)** as the fundamental defense layer, preventing accidental data leaks even if an application query lacks an explicit `WHERE tenant_id = ...` clause.

### Step 1: Database Table Policy Definition
```sql
-- Enable RLS on the table
ALTER TABLE publishing_posts ENABLE ROW LEVEL SECURITY;

-- Force RLS even for table owners/application users
ALTER TABLE publishing_posts FORCE ROW LEVEL SECURITY;

-- Define tenant isolation policy
CREATE POLICY tenant_isolation_policy ON publishing_posts
    FOR ALL
    USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
```

### Step 2: FastAPI Middleware Context Propagation
On every incoming HTTP request, the tenancy middleware verifies the user JWT, extracts `tenant_id`, and configures the PostgreSQL session:

```python
# app/core/tenancy.py
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

async def set_tenant_context(session: AsyncSession, tenant_id: str):
    await session.execute(
        text("SET LOCAL app.current_tenant_id = :tenant_id"),
        {"tenant_id": str(tenant_id)}
    )
```

---

## 3. Environment Modes & Tenant Scoping

### Mode 1: Internal Enterprise Mode
- Dedicated corporate deployment locked to a single master `Tenant`.
- Sub-tenancy represents regional branches, corporate divisions, or brand portfolios.
- Single Sign-On (SAML/Okta) mapped directly to role assignments.

### Mode 2: Commercial Multi-Tenant SaaS
- Multiple independent subscribing organizations share the database cluster.
- RLS guarantees 100% cryptographic separation of client records.
- Automated subscription entitlement checks enforce location limits and AI token caps.

### Mode 3: Demo / Sandbox Mode
- Ephemeral sandbox accounts populated with synthetic locations, reviews, and posts.
- All channel adapters operate in Mock Mode; zero external API requests.
