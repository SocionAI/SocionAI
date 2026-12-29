# Account Connection, Discovery & Business/Branch Mapping

## Lifecycle Workflows

1. **Authorize & Connect:** Initiate PKCE OAuth via `POST /api/v1/integrations/google-ads/oauth/authorize` and complete via `POST /api/v1/integrations/google-ads/oauth/callback`.
2. **Discover Customer & MCC Hierarchy:** `POST /api/v1/integrations/google-ads/discover` enumerates accessible accounts and MCC hierarchies, populating `google_ads_accounts` and syncing Prompt 17 `external_accounts`.
3. **Business / Branch Mapping:** `POST /api/v1/integrations/google-ads/mappings` binds a discovered `GoogleAdsAccount` to a SocionAI `Business` and optional `BusinessLocation` branch, enforcing RBAC (`google_ads:campaigns_manage` / `integrations:manage`) and Prompt 15 account quotas.
4. **Health & Reauthorization:** `GET /api/v1/integrations/google-ads/accounts/{id}/health` checks OAuth token freshness and account eligibility (revoked tokens, suspended customer status, or insufficient API access surface actionable reauthorization warnings).
5. **Disconnect:** `POST /api/v1/integrations/google-ads/accounts/{id}/disconnect` revokes credentials safely and disables mappings while preserving immutable audit history.
