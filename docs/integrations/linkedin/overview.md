# LinkedIn Integration Overview

The SocionAI LinkedIn Integration supports verified **Company Organization Pages** and **Authenticated Member Identities** within SocionAI's modular monolith (`apps/backend/app/modules/integrations/linkedin/`).

- **API Version & Required Headers:** Uses `LinkedIn-Version: 202611` (`Settings.LINKEDIN_API_VERSION`) and `X-Restli-Protocol-Version: 2.0.0` on all `/rest/` requests, complying with LinkedIn's rolling 12-month version sunset lifecycle.
- **Tenant Isolation & RBAC:** All 7 LinkedIn tables (`linkedin_member_profiles`, `linkedin_organizations`, `linkedin_business_mappings`, `linkedin_posts`, `linkedin_comments`, `linkedin_analytics_snapshots`, `linkedin_sync_logs`) enforce `organization_id` with PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY`.
- **Default Synchronization Cadence:** Retains **900s (15 minutes)** as the conservative default sync interval to respect LinkedIn's strict 24h midnight-UTC rate limits, with configurable intervals (`>= 300s`) reserved for vetted Standard Tier organizations.
