# Billing and Entitlements Management

**Document ID:** `PROD-BIL-001`  
**Classification:** Feature Gating & Quota Management Specification  
**Integration:** Redis (Real-Time Metering) + PostgreSQL (System of Record)  

---

## 1. Feature Entitlement Matrix

| Feature Key | Description | Starter (\$49/mo) | Professional (\$149/mo) | Agency (\$499/mo) | Enterprise (Custom) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `channels.gbp` | Google Business Profile | ✅ Included | ✅ Included | ✅ Included | ✅ Included |
| `channels.meta` | Facebook & Instagram | ✅ Included | ✅ Included | ✅ Included | ✅ Included |
| `channels.linkedin` | LinkedIn Company & Personal | ❌ Disabled | ✅ Included | ✅ Included | ✅ Included |
| `channels.x` | X (Twitter) Publishing | ❌ Disabled | ✅ Included | ✅ Included | ✅ Included |
| `channels.whatsapp` | WhatsApp Business CRM | ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `ai.image_studio` | AI Image Generation Studio | ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `ai.video_studio` | AI Video Script & Render | ❌ Disabled | ❌ Disabled | ❌ Disabled | ✅ Included |
| `agency.client_portals` | Multi-Client Agency Portals| ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `security.sso_scim` | SAML SSO & SCIM Provisioning| ❌ Disabled | ❌ Disabled | ❌ Disabled | ✅ Included |

---

## 2. In-Memory Quota Checking & Metering Protocol

To avoid hammering PostgreSQL on every API call, tenant entitlements and real-time usage meters are evaluated in **Redis**:

```mermaid
flowchart TD
    REQ["Incoming API Request (e.g. POST /api/v1/ai/generate-copy)"] --> MW["FastAPI Entitlement Guard"]
    MW --> CHECK_FLAG{"Feature Flag Enabled in Plan?"}
    CHECK_FLAG -- No --> ERR_PLAN["Return HTTP 403 Forbidden<br/>(UPGRADE_REQUIRED)"]
    CHECK_FLAG -- Yes --> CHECK_QUOTA{"Redis Counter < Monthly Token Cap?"}
    CHECK_QUOTA -- No --> ERR_QUOTA["Return HTTP 429 Rate Limited<br/>(TOKEN_BUDGET_EXHAUSTED)"]
    CHECK_QUOTA -- Yes --> EXECUTE["Execute Request & Increment Redis Meter"]
```

### Redis Key Conventions:
- **Entitlements Cache:** `tenant:{tenant_id}:entitlements` (Hash set, TTL: 1 hour).
- **Monthly Token Meter:** `meter:{tenant_id}:tokens:{YYYY_MM}` (Integer counter).
- **Monthly Location Meter:** `meter:{tenant_id}:active_locations` (Integer counter).
