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
| **PostgreSQL Database** | `marketing_platform_dev` (`damco_dev_db`) | `marketing_platform_qa` (`damco_qa_db`) | `marketing_platform_prod` (`damco_prod_db`) |
| **Redis Instance / Prefix** | `damco_dev_redis` (`dev_redis_secret` local only) | `damco_qa_redis` (isolated QA secret) | `damco_prod_redis` (Secret Manager secret) |
| **Object Storage Bucket** | `marketing-platform-media-dev` | `marketing-platform-media-qa` | `marketing-platform-media-prod` |
| **Sandbox Social Adapters** | `ENABLE_SANDBOX_MODE=true` | `ENABLE_SANDBOX_MODE=true` (isolated test sandboxes) | `ENABLE_SANDBOX_MODE=false` (strict live APIs only) |
| **AI Provider Mode** | Test/Sandbox or Dev metered keys | Dedicated QA metered keys / deterministic test harness | Production metered API keys / Tenant BYOK |
| **Billing Mode** | Stripe Test Mode (`sk_test_*`) | Stripe Test Mode (`sk_test_*`) | Stripe Live Mode (`sk_live_*`) via Secret Manager |
| **DEBUG Flag** | `true` | `false` | `false` (Startup fails if `true`) |
| **Promotion Entry Gate** | PR CI green on `dev` | Passing DEV gate + Release Impact Assessment | **Mandatory manual reviewer approval + QA E2E pass + Pre-deploy DB backup + Immutable SHA promotion** |
| **UI Environment Banner** | Blue/Neutral `[DEV]` | Amber `[QA]` | High-visibility Crimson Guard `[PROD]` |
| **Email & Mail Capture** | `local_capture` (`:1025` / Web `:8025` native or `mailpit`) | `smtp` (Isolated QA SMTP relay; no Mailpit) | `smtp` (Verified Production ESP; `local_capture`/`mailpit` blocked) |

---

## 2. Automated Cross-Environment Contamination Guards

Enforced in [`apps/backend/app/core/config.py`](file:///d:/scratch/Social_Media_Tool/apps/backend/app/core/config.py):

1. **`production` Fail-Safe:**
   - Rejects `DEBUG=true`, `dev_*` JWT keys, default dev AES/PostgreSQL/Redis credentials, wildcard `ALLOWED_HOSTS` or `OAUTH_ALLOWED_REDIRECT_URIS`, `EMAIL_PROVIDER=local_capture` / local SMTP hosts (`localhost`, `127.0.0.1`, `mailpit`), and any database URL or S3 bucket containing `_dev`, `-dev`, `_qa`, `-qa`, or `_test`.
2. **`qa` Fail-Safe:**
   - Rejects `dev_*` JWT keys, local dev AES/Postgres/Redis secrets, and any database URL or S3 bucket containing `_prod` or `-prod`.
3. **`development` / `testing` Fail-Safe:**
   - Rejects any database URL or S3 bucket targeting `_prod` or `-prod` production resources.
