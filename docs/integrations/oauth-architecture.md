# OAuth 2.0 Authorization & Callback Architecture

**Document ID:** `INT-OAUTH-2026-001`

---

## 1. OAuth Handshake Sequence

1. Authenticated user calls `POST /api/v1/integrations/providers/{provider_id}/authorize` with `redirect_uri`, optional `business_id` / `location_id`, and optional scope selection.
2. Backend validates RBAC (`integrations:connect`), business/branch delegation (`authorize_business_access`), allow-listed `redirect_uri`, and concurrency-safe Prompt 15 quotas.
3. Backend generates:
   - Cryptographically random single-use `state` (`secrets.token_urlsafe(32)`), storing only its SHA-256 hash (`state_hash`) and short TTL (`OAUTH_STATE_TTL_SECONDS`, default `600s`).
   - PKCE RFC 7636 `S256` pair (`code_verifier` / `code_challenge`) when supported by the provider; `code_verifier` is encrypted with AES-256-GCM bound to the tenant/session AAD.
   - Cryptographically random `nonce` when `provider.uses_nonce` is enabled (Google OIDC/OAuth).
4. Callback ingress (`GET /api/v1/integrations/oauth/callback/{provider_id}`):
   - Verifies caller's authenticated `TenantContext` matches `oauth_session.organization_id` and `oauth_session.user_id` (blocking Login CSRF).
   - Rejects unknown (`INVALID_OAUTH_STATE`), already-used (`REPLAYED_OAUTH_STATE`), provider-mismatched (`OAUTH_PROVIDER_MISMATCH`), redirect-mismatched (`INVALID_REDIRECT_URI`), or expired (`EXPIRED_OAUTH_STATE`) states.
   - Handles user decline (`error=access_denied`) cleanly (`OAUTH_AUTHORIZATION_CANCELLED`) with zero tokens persisted.
   - Exchanges authorization code via `IntegrationProviderAdapterPort.exchange_authorization_code`, stores encrypted tokens in `TokenVaultService`, records `GrantedScope`, and runs initial account discovery.

---

## 2. Refresh Rotation, Reauthorization & Disconnect

- Refresh flows replace access tokens and update rotated refresh tokens cleanly inside `TokenVaultService.refresh_credentials()`.
- Upstream refresh failures or revoked tokens never silently delete the `IntegrationConnection`; status transitions explicitly to `REAUTHORIZATION_REQUIRED` or `EXPIRED` for operator recovery via `POST /connections/{id}/reconnect`.
- Disconnecting (`POST /connections/{id}/disconnect`) optionally invokes upstream revocation, clears encrypted credential blobs, sets `revoked_at`, marks active `BusinessIntegrationMapping` and `WebhookSubscription` rows inactive, and preserves full audit history.
