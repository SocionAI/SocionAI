# ADR-0002: External Platform Integration Framework Module (`integrations`)

- **Status:** Accepted
- **Date:** 2026-11-25
- **Context:** Prompt 17 requires unified `/api/v1/integrations` endpoints, 10 external provider definitions, OAuth 2.0 + PKCE workflows, encrypted vault storage, webhooks, sync workers, and rate-limit resilience within the Modular Monolith (originally outlined generically under `channels` in `MODULE_CATALOG.md`).
- **Decision:** Implement the integration core under `apps/backend/app/modules/integrations/` with an explicit Port/Adapter abstraction (`IntegrationProviderAdapterPort` + `SandboxMockIntegrationAdapter`), AES-256-GCM `TokenVaultService` + `KeyManagementProvider`, and Celery background task execution routed onto the existing `"sync"` queue. Keep Prompt 16 `BusinessIntegrationPlaceholder` strictly intact for pre-OAuth planning metadata.
- **Consequences:** Subsequent prompts (GBP management, Meta publishing, Ads, GA4 reporting) implement concrete live adapters behind `IntegrationProviderAdapterPort` cleanly without changing OAuth, vault, webhook, tenant isolation, or sync orchestration infrastructure.
