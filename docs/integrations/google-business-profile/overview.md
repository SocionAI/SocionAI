# Google Business Profile (GBP) Integration — Overview

> **Provider Key:** `google_business_profile`  
> **Architecture Reuse:** Prompt 17 Integration Framework (`OAuthAuthorizationSession`, `TokenVaultService`, `IntegrationConnection`, `ExternalAccount`, `WebhookEvent`, `SyncJob`, `ProviderRateLimitState`) + Prompt 16 Business/Branch Hierarchy (`Business`, `BusinessLocation`, `BusinessOperatingHours`, `BusinessSpecialHours`) + Prompt 15 Entitlements.

---

## 1. Architecture Summary

SocionAI integrates **Google Business Profile** as the first production-structured external platform channel inside `apps/backend/app/modules/integrations/gbp/`.

Rather than creating parallel OAuth or token encryption layers, the GBP module layers directly onto Prompt 17:
- **OAuth & Vault:** `POST /api/v1/integrations/providers/google_business_profile/authorize` and `/api/v1/integrations/oauth/callback/google_business_profile` encrypt Google `access_token` and `refresh_token` payloads using AES-256-GCM with unique 12-byte IVs and tenant/connection AAD binding.
- **GBP Adapter & Client:** `GoogleBusinessProfileAdapter` implements `IntegrationProviderAdapterPort` alongside `GBPHttpClient` targeting official Google federated `v1` endpoints (`mybusinessaccountmanagement`, `mybusinessbusinessinformation`, `mybusinessnotifications`) and required legacy `v4` surfaces (`mybusiness.googleapis.com/v4` for Reviews, Local Posts, and Media).
- **Sandbox Safety Guarantee:** When `ENABLE_SANDBOX_MODE=true` or `ENVIRONMENT` is `development`, `testing`, or `sandbox`, zero live requests are dispatched to Google APIs. All flows execute deterministically against structured mock responses.

## 2. Module Layout

```text
apps/backend/app/modules/integrations/gbp/
├── models.py        # 7 RLS-enforced GBP PostgreSQL domain tables
├── schemas.py       # Strict Pydantic v2 request/response DTOs
├── client.py        # Official Google v1/v4 async HTTP client & error translator
├── adapter.py       # IntegrationProviderAdapterPort + sandbox simulation
├── sync_engine.py   # SocionAI <-> GBP field comparison, hours mapping & upserts
├── service.py       # RBAC, entitlements, vault auto-refresh, workflows
├── router.py        # /api/v1/integrations/google-business-profile/* REST API
└── tasks.py         # Celery Beat post scheduler ('publishing') & review sync ('sync')
```
