# X Developer App Setup & Tenant BYOK Credentials

- **Platform Env Vars:** `X_CLIENT_ID`, `X_CLIENT_SECRET`, `X_API_KEY`, `X_API_SECRET`.
- **Tenant BYOK Support:** Tenants can submit `byok_client_id` and `byok_client_secret` on `POST /oauth/authorize` or configure/rotate them on `PUT /connections/{connection_id}/byok`.
- **Cryptographic Protection:** Secrets are encrypted via `TokenVaultService` (AES-256-GCM, unique 12-byte IV per write, AAD bound to organization + connection ID) and never exposed in logs or API responses.
- **Starter Enforcement (`X-QUOTA-001`):** Plans disabling `integration.x.platform_credentials` enforce BYOK before connecting.
