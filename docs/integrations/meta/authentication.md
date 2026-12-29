# Meta Authentication, Long-Lived Exchange & Page Token Vaulting

SocionAI supports both verified Meta authentication options:

1. **Facebook Login for Business (`FACEBOOK_LOGIN`):**
   - Authorizes via `https://www.facebook.com/{version}/dialog/oauth` with PKCE `S256` and single-use hashed `state`.
   - Exchanges temporary `code` on `/oauth/access_token`, then immediately performs server-side `grant_type=fb_exchange_token` exchange for a **~60-day long-lived User Access Token**.
   - Discovered Facebook Pages include per-Page Access Tokens via `GET /me/accounts`; SocionAI encrypts every Page Access Token using `TokenVaultService` (AES-256-GCM + unique 12-byte CSPRNG IV + `org:{org_id}|conn:{conn_id}|page:{page_id}` AAD) into `meta_facebook_pages.page_access_token_encrypted`. Plaintext Page tokens are never exposed in JSON metadata or HTTP responses.
2. **Instagram API with Instagram Login (`INSTAGRAM_LOGIN`):**
   - Authorizes directly at `https://www.instagram.com/oauth/authorize` without requiring a linked Facebook Page (`instagram_business_*` scopes).
   - Exchanges code at `https://api.instagram.com/oauth/access_token`, upgrades via `ig_exchange_token` (~60 days), and refreshes proactively using `ig_refresh_token`.
3. **Revocation & Key Rotation:** Org key rotation (`rotate_org_vault_keys`) re-encrypts both `integration_credentials` and vaulted `meta_facebook_pages.page_access_token_encrypted`.
