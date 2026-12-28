# Render Backend Deployment Guide (`Social_Media_Tool` / SocionAI)

**Document ID:** `ENG-DEP-003`  
**Complements:** [`VERCEL_DEPLOYMENT_GUIDE.md`](VERCEL_DEPLOYMENT_GUIDE.md), [`VPS_DEPLOYMENT_GUIDE.md`](VPS_DEPLOYMENT_GUIDE.md), and [`ENVIRONMENT_MATRIX.md`](ENVIRONMENT_MATRIX.md)  
**Authoritative Gate:** All `DEV -> QA -> PROD` promotions remain governed by `.agents/skills/release-governance/SKILL.md`.

---

## 1. Service Mapping on Render

When hosting the backend stack on Render while Vercel serves `apps/web-admin` and `apps/web-customer`:

| Render Resource | Type | Root / Command | Notes |
| :--- | :--- | :--- | :--- |
| `socionai-backend` | Web Service (Python `uv`/3.12+) | Build: `cd apps/backend && pip install uv && uv sync --frozen` · Start: `cd apps/backend && uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT` | Expose `/health` and run `platform_ops.analyzer` + pre-deploy backup check before migrations |
| `socionai-celery-worker` | Background Worker | Start: `cd apps/backend && uv run celery -A app.core.celery_app worker -Q publishing,ai_gen,sync,webhooks -l info` | Shares secret Env Group with API |
| `socionai-celery-beat` | Background Worker (Single Instance) | Start: `cd apps/backend && uv run celery -A app.core.celery_app beat -l info` | Never scale Beat > 1 instance; relies on Redlock |
| PostgreSQL 16 & Redis | Managed DB / Key Value | Internal private URLs | Keep `DEV`, `QA`, `PROD` strictly isolated per `ENVIRONMENT_MATRIX.md` |

## 2. Database Migrations & Security Rules
- **Pre-Deploy Migration Command:** `cd apps/backend && uv run alembic upgrade head` (only after verified `PlatformBackupRecord` on `PROD` per `release-governance`).
- Never set `DEBUG=True`, `EMAIL_PROVIDER=local_capture`, localhost SMTP, or `_dev`/`_qa` resource names when `ENVIRONMENT=production` (`apps/backend/app/core/config.py` startup checks reject them).
- Configure backend `CORS_ORIGINS` strictly for your Vercel `web-admin` and `web-customer` HTTPS origins.

## 3. Pre-Deploy Verification Gate
1. Run `pnpm cspell`, `uv run ruff check apps/backend`, `uv run pytest`, and `pnpm --filter web-admin type-check`.
2. Verify responsive layout across Portrait & Landscape (`tests/e2e/playwright/responsive-layout.spec.ts`).
3. Log release evidence in `docs/testing/` (`Test-Case-Register.xlsx`, `test_result/test_report.html`, `test_result.zip`).
