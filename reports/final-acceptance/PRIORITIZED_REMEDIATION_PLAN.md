# PRIORITIZED REMEDIATION PLAN

## P0 – Release Blockers

| Finding ID | Description | Evidence | Impact | Affected Module | Recommended Correction | Dependencies | Suggested Prompt |
|---|---|---|---|---|---|---|---|
| **REM-001** | Remote CI/CD artifact delivery, migration runner & DR restore executor unimplemented | `.github/workflows/deploy-prod.yml`, `promote-qa.yml`, `deploy-dev.yml` (`exit 1`); `enterprise.ps1` | Cannot deploy or restore QA/PROD | `.github/workflows/`, `platform_ops`, `enterprise.ps1` | Implement container/artifact registry push, OIDC/KMS secret binding, remote migration & verified restore executor, then remove `exit 1` blockers | External cloud/VPS target + secrets | **Prompt 39** |
| **REM-002** | Live Stripe & Razorpay payment execution disabled (HTTP 503) | `apps/backend/app/modules/billing/gateways/factory.py:30-34` | Commercial SaaS billing fails in non-sandbox | `apps/backend/app/modules/billing/` | Implement real Stripe & Razorpay SDK adapters with webhook signature verification, idempotency, and live sandbox test keys | Stripe/Razorpay test/live keys | **Prompt 40** |

## P1 – High Priority

| Finding ID | Description | Evidence | Impact | Affected Module | Recommended Correction | Dependencies | Suggested Prompt |
|---|---|---|---|---|---|---|---|
| **REM-003** | Live external social/ad/SEO/AI provider credentials & webhooks unverified | `integrations/*/adapter.py`, `ai_engine/gateway.py` | Live publishing, inbox webhooks, and AI calls unverified outside sandbox | `integrations`, `ai_engine`, `publishing`, `inbox`, `seo` | Connect staging OAuth apps & API keys, run live smoke tests (without bulk/spam), verify webhook signatures | Vendor app approvals | **Prompt 41** |
| **REM-004** | Full-stack Playwright E2E & native mobile APK/IPA device QA not executed in current release gate | `responsive-layout.spec.ts` bare run blocked by `observeRealApi`; `apps/mobile` only exported JS bundle | End-to-end browser & native mobile runtime unverified on target env | `tests/e2e/`, `apps/mobile/` | Run `.\enterprise.ps1 -Action e2e` for full-stack evidence and run EAS build + device/emulator smoke test | Isolated E2E env / EAS | **Prompt 42** |
| **REM-005** | Production SMTP relay & AV malware scanning for uploaded assets unconfigured | `config.py` (`local_capture` default), `ADR-0032` | Production emails & malware scanning not active | `app/common/email.py`, `creative_studio` | Configure PROD SMTP relay credentials and integrate ClamAV/S3 scan hook | Infra/SMTP relay | **Prompt 43** |

## P2 – Medium Priority

| Finding ID | Description | Evidence | Impact | Affected Module | Recommended Correction | Dependencies | Suggested Prompt |
|---|---|---|---|---|---|---|---|
| **REM-006** | `ALLOWED_HOSTS=["*"]` default & AI RPM limiter fails open on Redis outage | `config.py:47`, `ai_engine/service.py:217` | Weakened host header / rate-limit defense in misconfigured prod | `app/core/config.py`, `ai_engine` | Reject `*` in `ALLOWED_HOSTS` when `ENVIRONMENT=production`; add local fallback limiter | None | **Prompt 44** |
| **REM-007** | Documentation drift in `KNOWN_ISSUES.md` & `IMPLEMENTATION_STATUS.md` | `KNOWN_ISSUES.md:28-30`, `IMPLEMENTATION_STATUS.md:151` | Misleading Python version & Milestone 9 status | `docs/project-management/` | Sync Python `3.15.2` and Milestone 9–30 summary table | None | **Prompt 44** |

## P3 – Low Priority

| Finding ID | Description | Evidence | Impact | Affected Module | Recommended Correction | Dependencies | Suggested Prompt |
|---|---|---|---|---|---|---|---|
| **REM-008** | Minor test & CORS/UI hygiene (`act(...)` warning, `asyncio_default_fixture_loop_scope`, CORS `allow_headers=["*"]`, route splitting) | `oauth_popup.test.tsx`, `scripts/testing/tests`, `main.py:93` | Console noise in tests; large single-page portal bundles | `web-customer`, `main.py`, `pyproject.toml` | Wrap async test state updates in `act()`, set root pytest config, restrict CORS headers | None | **Prompt 45** |
