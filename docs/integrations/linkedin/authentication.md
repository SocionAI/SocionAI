# LinkedIn OAuth 2.0, OpenID Connect & Token Lifecycle

- **Authorization Code Flow Endpoints:**
  - Authorize: `https://www.linkedin.com/oauth/v2/authorization` (`scope` space-separated)
  - Token / Refresh: `https://www.linkedin.com/oauth/v2/accessToken`
  - Introspection: `https://www.linkedin.com/oauth/v2/introspectToken`
  - Revoke: `https://www.linkedin.com/oauth/v2/revoke`
- **Access & Conditional Refresh Tokens:**
  - Standard OAuth access tokens expire after **60 days (`5,184,000` seconds)**.
  - Programmatic **refresh tokens** (**365-day non-sliding TTL**) are issued **only** to vetted Community Management / Marketing Developer Platform partners.
  - When a self-serve connection has no `refresh_token` and expires, `LinkedInService._get_valid_connection_token` marks the connection `REAUTHORIZATION_REQUIRED` and raises `LINKEDIN_REAUTH_REQUIRED` (`401`) cleanly rather than failing unpredictably.
- **Storage:** All tokens are stored strictly encrypted inside `TokenVaultService` (AES-256-GCM unique 12B IVs per write, tenant/connection AAD).
