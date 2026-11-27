# OAuth 2.0 PKCE & 2-Hour Refresh Token Lifecycle

- **Authorize URL:** `https://x.com/i/oauth2/authorize` with mandatory PKCE `S256` challenge.
- **Token URL:** `POST https://api.x.com/2/oauth2/token` (supports Confidential Basic Auth + Public PKCE).
- **Revoke URL:** `POST https://api.x.com/2/oauth2/revoke`.
- **2-Hour Token Lifetime:** X user access tokens expire every `7200` seconds; `offline.access` provides refresh tokens rotated automatically within 10 minutes of expiry.
- **Missing Refresh Recovery:** Connections expiring without `offline.access` transition cleanly to `REAUTHORIZATION_REQUIRED`.
