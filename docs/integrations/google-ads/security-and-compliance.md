# Security, Multi-Tenancy & Compliance (`google_ads`)

## Cryptographic & Secret Controls

- **TokenVault (AES-256-GCM):** All OAuth access and refresh tokens are encrypted at rest with a unique 12-byte random IV (`os.urandom(12)`) per encryption call.
- **Developer Token & Client Secret Isolation:** Legacy `GOOGLE_ADS_DEVELOPER_TOKEN` (if configured) and `GOOGLE_CLIENT_SECRET` remain strictly server-side in environment variables / KMS. They are redacted from exceptions, logs, OpenAPI schemas, and frontend DTOs.
- **SSRF Defense:** All ad Final URLs (`final_urls`) and landing links are verified against RFC 1918 / RFC 3927 / loopback / link-local (`169.254.169.254`) blocklists before persistence or upstream dispatch.

## Tenant Isolation, RBAC & Financial Governance

- All 10 Google Ads database tables enforce `organization_id: UUID`, composite `(organization_id, created_at DESC)` B-tree indexes, and PostgreSQL **`ENABLE + FORCE ROW LEVEL SECURITY`**.
- Scoped RBAC permissions: `google_ads:view`, `google_ads:campaigns_manage`, `google_ads:budgets_approve`, `google_ads:ads_manage`, `google_ads:reports_read`.
- Every connect, map, campaign mutation, budget adjustment, pause/resume, activation, and disconnect emits an immutable `IntegrationAuditLog` entry capturing `actor_user_id`, `organization_id`, and sanitized resource metadata.
- **Spend Confirmation:** Activating campaigns (`ENABLED`) or increasing budgets requires `confirm_spend_action=True`, `GOOGLE_ADS_BUDGETS_APPROVE`, and passes ceiling validation (`GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS`).
