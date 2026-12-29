# Google Business Profile — OAuth 2.0, Scopes & Token Lifecycle

---

## 1. Official OAuth 2.0 Flow

SocionAI uses Prompt 17's OAuth 2.0 + PKCE (`S256`) session framework for `google_business_profile`:
- **Authorization URL:** `https://accounts.google.com/o/oauth2/v2/auth`
- **Token Endpoint:** `https://oauth2.googleapis.com/token`
- **Revocation Endpoint:** `https://oauth2.googleapis.com/revoke`
- **Mandatory Access Parameters:** `access_type=offline`, `prompt=consent`, `include_granted_scopes=true` so Google issues a long-lived `refresh_token`.

## 2. Scopes

| Scope | Required | Purpose |
| :--- | :---: | :--- |
| `https://www.googleapis.com/auth/business.manage` | Yes | Account groups, locations, business info updates, reviews & replies, local posts, media, notifications |
| `openid` | Optional | Google OIDC subject resolution |
| `email` | Optional | Connected Google identity identification |
| `profile` | Optional | Display profile metadata |

## 3. Token Encryption & Automatic Recovery

1. Access and refresh tokens are encrypted at rest inside `integration_credentials` using **AES-256-GCM** with per-write 12-byte random IVs and AAD `org:{organization_id}|conn:{connection_id}`.
2. Before any GBP operation (`_get_valid_access_token`), SocionAI checks expiry with a 60-second safety margin and proactively exchanges `refresh_token`.
3. If Google returns `401 UNAUTHENTICATED` (`OAUTH_REVOKED`), `_run_with_token_refresh_retry` attempts one automatic token refresh and retries the operation once; if refresh fails (`invalid_grant`), the connection transitions to `REAUTHORIZATION_REQUIRED` without deleting customer business records or historical reviews/posts.
