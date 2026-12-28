# Developer Portal & SDK Hub Guide

## OAuth Developer Apps
- **Endpoint:** `POST/GET /api/v1/ecosystem/developer/apps` (also surfaced in `EcosystemHubPanel.tsx` on `customer-portal`).
- **Credential Hygiene:** `client_id` (`socionai_app_*`) is persisted; `client_secret` (`socionai_sec_*`) is returned once at creation and stored strictly as a SHA-256 hash (`client_secret_hash`).
- **SDK Distribution Specs:** `GET /api/v1/ecosystem/developer/sdks` exposes official language SDK metadata (`sdk_key`, `language`, `package_name`, `latest_version`, `docs_url`).
