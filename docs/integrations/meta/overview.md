# Meta Integration Overview

The SocionAI Meta Integration unifies **Facebook Pages** and **Instagram Professional (`BUSINESS` / `MEDIA_CREATOR`)** workflows on top of SocionAI's Prompt 17 Integration Framework and Prompt 16 Business/Branch Hierarchy.

- **Graph API Target:** `v27.0` (configured via `META_GRAPH_API_VERSION`).
- **Registry Aliases:** Supports both `facebook` / `instagram` canonical keys and `meta_facebook` / `meta_instagram` slugs cleanly.
- **Tenant Isolation:** Every Meta domain table enforces `organization_id` plus PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`20261125_0009_meta_integration_schema.py`), strict Prompt 16 agency `restricted_business_ids`, and branch-scoped RBAC.
- **Zero Duplicate Infrastructure:** Reuses `IntegrationConnection`, `OAuthAuthorizationSession`, `TokenVaultService`, `WebhookRoutingIndex`, `WebhookEvent`, `ProviderRateLimitState`, `SyncJob`, and `IntegrationAuditLog`.
