# Provider Configuration, Environment Variables & Onboarding Procedure

**Document ID:** `INT-CFG-2026-001`

---

## 1. Sandbox Mock Mode vs. Live Production Distinction

| Mode | Configuration | Behavior |
| :--- | :--- | :--- |
| **Local / Test / Sandbox** | `ENABLE_SANDBOX_MODE=true` or `ENVIRONMENT in {development, testing, sandbox}` | `get_integration_adapter()` resolves `SandboxMockIntegrationAdapter`. Zero external network calls or real API keys used. |
| **Live Production** | `ENABLE_SANDBOX_MODE=false` and `ENVIRONMENT=production` | Rejects dev keys at startup; requires configured OAuth app credentials and approved provider adapters (`Prompt 18+`). |

---

## 2. Required Environment Variables (Zero Committed Secrets)

- **Token Vault & KMS:** `AES_SECRET_KEY`, `AES_KEY_VERSION`, `AES_ROTATION_KEYS`, `INTEGRATION_KMS_PROVIDER` (`local_env`, `aws_kms`, `gcp_kms`)
- **OAuth Redirect Allow-List & Windows:** `OAUTH_ALLOWED_REDIRECT_URIS`, `OAUTH_STATE_TTL_SECONDS`, `WEBHOOK_REPLAY_WINDOW_SECONDS`, `DEFAULT_INTEGRATION_SYNC_INTERVAL_SECONDS`
- **Google:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `GOOGLE_ADS_DEVELOPER_TOKEN`
- **Meta & WhatsApp:** `META_APP_ID`, `META_APP_SECRET`, `META_WEBHOOK_VERIFY_TOKEN`, `WHATSAPP_APP_ID`, `WHATSAPP_APP_SECRET`
- **LinkedIn / X / Pinterest:** `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `X_CLIENT_ID`, `X_CLIENT_SECRET`, `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`

---

## 3. Local Mock & Webhook Testing Procedure

1. Apply database migrations (`uv run alembic -c apps/backend/alembic.ini upgrade head`).
2. Seed baseline providers, taxonomy, plans, and dev roles (`uv run python scripts/seed_default_accounts.py`).
3. Keep `ENABLE_SANDBOX_MODE=true` in local `.env`; trigger OAuth via `POST /api/v1/integrations/providers/{key}/authorize`, exchange any non-error `code` at `/api/v1/integrations/oauth/callback/{key}`, and sign local test webhooks using HMAC-SHA256 (`sha256=<hex>`) with `mock_webhook_signing_secret`.

---

## 4. Onboarding a New Provider

1. Verify official API endpoints, scopes, quotas, and unsupported limitations in `docs/integrations/<provider>.md`.
2. Add a `ProviderSeedSpec` entry to `apps/backend/app/modules/integrations/catalogue_data.py`.
3. Add deterministic account/capability fixtures to `SandboxMockIntegrationAdapter`.
4. Run `seed_default_integration_catalogue()` idempotently — zero schema migrations required.
