# External Platform Readiness & Integration Metadata

> **Document ID:** `INT-BIZ-2026-001`  
> **Status:** Readiness Foundation Implemented (Prompt 16 / Milestone 6)

---

## 1. Supported Future Channels (`IntegrationPlatform`)

`BusinessIntegrationPlaceholder` prepares business and branch integration metadata without executing live OAuth flows or API calls:

- `GOOGLE_BUSINESS_PROFILE` (Business & Location level)
- `FACEBOOK_PAGE`
- `INSTAGRAM_BUSINESS`
- `LINKEDIN_PAGE`
- `X_PROFILE`
- `YOUTUBE_CHANNEL`
- `PINTEREST_BOARD`
- `WHATSAPP_BUSINESS`

---

## 2. Business-Level vs. Branch-Level Connections

- Setting `location_id = NULL` tracks organization/business-level channel readiness (e.g., brand LinkedIn page or primary Instagram account).
- Setting `location_id = <UUID>` tracks localized branch connections (e.g., individual storefront Google Business Profile locations), enforced uniquely via `uq_business_location_platform`.
- Tracks `account_identifier`, `connection_status` (`DISCONNECTED`, `CONNECTED`, `NEEDS_REAUTH`), `sync_status` (`IDLE`, `SYNCING`, `ERROR`), and `last_synced_at`.
- **Zero Secrets Stored:** Plaintext tokens and credentials are strictly rejected at schema validation (`422 Unprocessable Entity`).
