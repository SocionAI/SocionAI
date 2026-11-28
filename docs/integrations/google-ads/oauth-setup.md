# Google OAuth 2.0 Configuration (`google_ads`)

## OAuth Endpoints & Protocol

- **Authorization Endpoint:** `https://accounts.google.com/o/oauth2/v2/auth`
- **Token Endpoint:** `https://oauth2.googleapis.com/token`
- **Revocation Endpoint:** `https://oauth2.googleapis.com/revoke`
- **Flow:** OAuth 2.0 Authorization Code with **PKCE (`S256`)**, HMAC-signed short-lived `state` (Redis + `oauth_authorization_sessions`), and `nonce`.
- **Mandatory Query Parameters:** `access_type=offline`, `prompt=consent` (guarantees refresh token issuance during onboarding and reauthorization).

## Least-Privilege OAuth Scopes

- Required operational scope: `https://www.googleapis.com/auth/adwords`
- Optional identity scopes (for displaying the connected Google operator label cleanly): `openid`, `email`
- Never requests broad YouTube, Analytics (`analytics.readonly`), or Drive/Workspace scopes on Google Ads connections.

## Secret & Token Handling

- OAuth Client ID (`GOOGLE_CLIENT_ID`) and Client Secret (`GOOGLE_CLIENT_SECRET`) are loaded from environment/secret storage via `ProviderOAuthConfig` and are never exposed to `web-customer` or mobile clients.
- Access tokens and refresh tokens are encrypted at rest inside `integration_credentials` via `TokenVaultService` using **AES-256-GCM** with unique 12-byte random IVs per write.
- **Unpublished OAuth App Caveat:** While a Google Cloud OAuth consent screen remains in `"Testing"` status, Google revokes refresh tokens after **7 days**. Publishing the OAuth consent screen removes the 7-day expiry ceiling.
