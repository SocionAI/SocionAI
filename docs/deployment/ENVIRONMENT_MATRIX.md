# Three-Environment Architecture Matrix (DEV / QA / PROD)

**Document ID:** `ENG-ENV-MATRIX-001`  
**Effective Milestone:** Prompt 31 — Enterprise Environment Management, CI/CD & Release Governance  
**Applies To:** `apps/backend`, Celery `worker`/`beat`, `apps/web-admin`, `apps/web-customer`, `apps/mobile`

---

## 1. Strict Environment Separation Matrix

Every environment operates with completely independent compute, PostgreSQL databases, Redis keyspaces/brokers, object storage buckets, domain origins, encryption keys, OAuth apps, and AI/billing keys.

| Property | DEV (`development`) | QA (`qa`) | PROD (`production`) |
| :--- | :--- | :--- | :--- |
| **Git Branch** | `dev` | `qa` | `main` (protected) |
| **Env Template** | `.env.dev.example` | `.env.qa.example` | `.env.production.example` |
| **Docker Compose Overlay** | `infrastructure/docker/docker-compose.dev.yml` | `infrastructure/docker/docker-compose.qa.yml` | `infrastructure/docker/docker-compose.prod.yml` |
| **PostgreSQL Database** | `marketing_platform_dev` (`socionai_dev_db`) | `marketing_platform_qa` (`socionai_qa_db`) | `marketing_platform_prod` (`socionai_prod_db`) |
| **Redis Instance / Prefix** | `socionai_dev_redis` (`dev_redis_secret` local only) | `socionai_qa_redis` (isolated QA secret) | `socionai_prod_redis` (Secret Manager secret) |
| **Object Storage Bucket** | `marketing-platform-media-dev` | `marketing-platform-media-qa` | `marketing-platform-media-prod` |
| **Sandbox Social Adapters** | `ENABLE_SANDBOX_MODE=true` | `ENABLE_SANDBOX_MODE=true` (isolated test sandboxes) | `ENABLE_SANDBOX_MODE=false` (strict live APIs only) |
| **AI Provider Mode** | Test/Sandbox or Dev metered keys | Dedicated QA metered keys / deterministic test harness | Production metered API keys / Tenant BYOK |
| **Billing Execution** | Sandbox mock for every provider choice | Sandbox mock when explicitly enabled; otherwise `503 BILLING_PROVIDER_UNAVAILABLE` | Non-sandbox execution blocked with `503 BILLING_PROVIDER_UNAVAILABLE` |
| **Supplied Billing API Key Mode** | Test keys only | Test keys only | Approved live keys only; configuration does not enable execution |
| **DEBUG Flag** | `true` | `false` | `false` (Startup fails if `true`) |
| **Promotion Entry Gate** | PR CI green on `dev` | Passing DEV gate + Release Impact Assessment | **Mandatory manual reviewer approval + QA E2E pass + Pre-deploy DB backup + Immutable SHA promotion** |
| **UI Environment Banner** | Blue/Neutral `[DEV]` | Amber `[QA]` | High-visibility Crimson Guard `[PROD]` |
| **Email & Mail Capture** | `local_capture` (`:1025` / Web `:8025` native or `mailpit`) | `smtp` (Isolated QA SMTP relay; no Mailpit) | `smtp` (Verified Production ESP; `local_capture`/`mailpit` blocked) |

---

## 2. Automated Cross-Environment Contamination Guards

Enforced in [`apps/backend/app/core/config.py`](file:///d:/GitHub/rakshakar/SocionAI/apps/backend/app/core/config.py):

1. **`production` Fail-Safe:**
   - Rejects `DEBUG=true`, `dev_*` JWT keys, default dev AES/PostgreSQL/Redis credentials, wildcard `ALLOWED_HOSTS` or `OAUTH_ALLOWED_REDIRECT_URIS`, `EMAIL_PROVIDER=local_capture` / local SMTP hosts (`localhost`, `127.0.0.1`, `mailpit`), and any database URL or S3 bucket containing `_dev`, `-dev`, `_qa`, `-qa`, or `_test`.
2. **`qa` Fail-Safe:**
   - Rejects `dev_*` JWT keys, local dev AES/Postgres/Redis secrets, and any database URL or S3 bucket containing `_prod` or `-prod`.
3. **`development` / `testing` Fail-Safe:**
   - Rejects any database URL or S3 bucket targeting `_prod` or `-prod` production resources.
4. **Payment configuration Fail-Safe:**
   - Supplied Stripe secret/restricted and publishable keys, and Razorpay key IDs, must use test prefixes outside production and live prefixes in production. This includes `testing`, `sandbox` and `staging` in the non-production group, regardless of selected provider.
   - A Stripe webhook secret must be a separate `whsec_` signing secret. A supplied Razorpay API secret requires a key ID. Opaque webhook secrets still require separate environment-specific provisioning; validation cannot infer their real account or mode.
   - Empty credentials are valid. Private payment fields use `SecretStr`, are excluded from representation/serialization, and validation error text hides input values.

## 3. Payment configuration readiness

`DEFAULT_PAYMENT_PROVIDER` accepts `mock`, `stripe` or `razorpay` and defaults to
`mock`. Recognized credential fields are `STRIPE_SECRET_KEY`,
`STRIPE_WEBHOOK_SECRET`, `STRIPE_PUBLISHABLE_KEY`, `RAZORPAY_KEY_ID`,
`RAZORPAY_KEY_SECRET` and `RAZORPAY_WEBHOOK_SECRET`. The
[billing configuration contract](../product/BILLING_AND_ENTITLEMENTS.md#payment-configuration-readiness)
defines each field and its mode checks.

All credentials remain blank in the tracked example files. The real `.env` and
other private environment files were not modified. Later approved configuration
must use isolated private environment files or resolved secret-manager values;
keep references and credentials out of tracked files and diagnostic output.
Current Compose passes these fields only to `backend`, `worker` and `beat`, never
to the frontend services or migration job.

Configuration is not provider activation. DEV/testing/sandbox or explicit sandbox
mode still use the sandbox mock. Non-sandbox execution remains blocked for every
provider selection until a real provider executor is implemented and verified.
No live payment, provider account approval, QA/PROD deployment or live integration
completion is implied. See [ADR-0023](../adr/0023-payment-configuration-readiness.md).

## Native DEV file binding

Native control commands require explicit database, migration, Redis, S3 and mail
settings in the selected DEV file. Optional MIGRATION_DATABASE_URL and
S3_PUBLIC_ENDPOINT_URL overrides may be blank. Older files need missing fields
added explicitly; no private file is rewritten automatically. After validation,
SOCIONAI_ENV_FILE binds the backend to that exact file, preventing an unrelated cwd
.env from supplying blank or omitted settings on Windows. See
[ADR-0025](../adr/0025-explicit-local-operation-targets.md). Docker environment
configuration remains separate; no QA/PROD runtime operation is authorized here.
