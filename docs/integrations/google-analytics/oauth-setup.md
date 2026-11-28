# GA4 OAuth 2.0 & Authorization Guide

## Flow Overview
- **Mechanism:** Google OAuth 2.0 Authorization Code + PKCE (`S256`) using `access_type=offline` and `prompt=consent` via shared `IntegrationConnection` and `TokenVaultService` AES-256-GCM encryption (unique 12-byte IV + org/connection AAD binding).
- **Least-Privilege Default:** Requests `https://www.googleapis.com/auth/analytics.readonly` (+ `openid`, `email`).
- **State Protection:** Single-use signed OAuth state persisted with 600s TTL in PostgreSQL (`oauth_authorization_sessions`).

## Endpoints
- `POST /api/v1/integrations/google-analytics/oauth/authorize`
- `POST /api/v1/integrations/google-analytics/oauth/callback`
- `POST /api/v1/integrations/google-analytics/properties/{property_db_id}/disconnect`

## Lifecycle & Error States
- Tokens expire in ~3600s and refresh automatically via `refresh_token` when `<= 5 minutes` remain.
- Revoked grants transition the connection to `REAUTHORIZATION_REQUIRED`.
- Frontend applications never receive decrypted access or refresh tokens.
