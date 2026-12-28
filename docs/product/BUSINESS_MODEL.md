# Business Model: Multi-Tenancy Architecture Dual Enterprise Platform & Multi-Tenant SaaS

**Document ID:** `BUS-MOD-001`  
**Classification:** Strategic Business Model Specification  
**Architecture Impact:** Tenant Hierarchy, Feature Entitlements, Metering, and Isolation  

---

## 1. Operating Model Overview

The platform implements **Multi-Tenancy Architecture**, a unified architecture that powers three distinct deployment configurations from a single codebase:

```mermaid
flowchart TD
    subgraph CoreEngine["Unified Core Architecture (FastAPI + PostgreSQL + Celery)"]
        TEN["Tenancy Middleware"]
        SEC["RLS Isolation"]
        CONF["Environment Feature Flags"]
    end

    CoreEngine --> ENV1["1. Internal Enterprise Deployment<br/>Single-tenant enterprise mode | On-prem/Private VPC | SSO/SCIM"]
    CoreEngine --> ENV2["2. Commercial Multi-Tenant SaaS<br/>Public cloud | Self-serve signup | Tiered subscription & metering"]
    CoreEngine --> ENV3["3. Demo / Sandbox Mode<br/>Sales demos | Deterministic mock adapters | Zero external API costs"]
```

---

## 2. Operating Environment Comparison

| Operational Feature | 1. Internal Enterprise | 2. Commercial SaaS | 3. Demo / Sandbox |
| :--- | :--- | :--- | :--- |
| **Tenancy Isolation** | Dedicated database or dedicated schema; single root tenant. | Shared database with PostgreSQL Row-Level Security (RLS). | Ephemeral or shared sandbox schema with deterministic seed records. |
| **Identity & Access** | Corporate SAML/Okta SSO; SCIM user provisioning; LDAP sync. | Self-service email/password, Google Social Login, Magic Links. | Preset demo accounts (Agency Admin, Business Owner, Review Manager). |
| **External Social APIs** | Dedicated corporate developer apps with elevated rate limits. | Shared commercial developer apps with tenant OAuth delegation. | 100% Mock Adapters; zero external network requests. |
| **Billing & Metering** | Annual enterprise licensing contract; custom SLA; unmetered. | Tiered monthly/annual billing via Stripe; per-seat and token metering. | Free / Unmetered; synthetic credits for testing. |
| **Compliance Tier** | Dedicated audit log streaming (SIEM), GDPR/HIPAA compliance enclaves. | Standard GDPR, CCPA, SOC2 Type II compliance. | Non-production mock compliance. |

---

## 3. Organizational Hierarchy & Target Customers

The platform models complex multi-layered business relationships:

```mermaid
erDiagram
    PLATFORM_OPERATOR ||--o{ TENANT : provisions
    TENANT ||--o{ ORGANIZATION : divides_into
    ORGANIZATION ||--o{ BUSINESS : manages
    BUSINESS ||--o{ LOCATION : contains
    LOCATION ||--o{ CHANNEL_ACCOUNT : binds
```

### Supported Customer Profiles:
1. **Internal Enterprise Departments:**
   - E.g., Global brand marketing team managing regional divisions (North America, EMEA, APAC) with local franchise stores.
2. **Digital Marketing Agencies:**
   - E.g., An agency with 50 clients. The agency represents a `Tenant`, each client is an `Organization` or `Business`, and client locations are managed under distinct workspaces.
3. **Multi-Location Retail / Franchises:**
   - E.g., Restaurant or retail chain with 100+ physical stores requiring centralized brand content and localized Google Business Profile management.
4. **Single Small/Medium Business (SMB):**
   - E.g., Independent business owner managing 1 location with connected GBP, Instagram, and Facebook accounts.

---

## 4. Commercial SaaS Subscription Tiers

| Tier Name | Target Segment | Locations Included | Monthly Price (USD) | AI Token Quota / Mo | Channels Included |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Starter** | Solo Entrepreneurs, SMBs | 1 Location | \$49 / mo | 100,000 tokens (~50 posts) | GBP, Facebook, Instagram |
| **Professional** | Growing Businesses | Up to 5 Locations | \$149 / mo | 500,000 tokens (~250 posts) | GBP, Meta, LinkedIn, X |
| **Agency Growth** | Marketing Agencies | Up to 25 Locations | \$499 / mo | 2,500,000 tokens + Image Studio | All channels + WhatsApp CRM |
| **Enterprise** | Large Brands / Franchises | Unlimited Locations | Custom Quote | Custom Pooled Quota + Dedicated Models | All channels + Custom SLA + SSO |

---

## 5. Usage Metering & Overages

For commercial SaaS tiers, resource consumption is tracked in real-time in Redis and flushed to PostgreSQL:

- **AI Token Metering (`meter.ai_tokens`):** Sum of input and output tokens consumed across LLM providers.
- **AI Media Generation (`meter.ai_images`, `meter.ai_videos`):** Surcharges per generated image ($0.04/image) or video script/render.
- **Connected Channels (`meter.connected_channels`):** Additional location channels beyond plan limits billed at \$10/location/mo.
- **WhatsApp Conversation Units (`meter.whatsapp_conversations`):** Pass-through Meta conversation charges + \$0.005 platform service fee.
