# ADR-0013: Unified Campaign Management, Reusable UI Primitives, Local DEV Mail Capture & Cryptographic Email OTP

- **Status:** Accepted  
- **Date:** 2026-11-29  
- **Milestone:** Prompt 32 — Campaign Management, Reusable Development Skills & Marketing Campaign Orchestration  

---

## Context

Enterprise growth teams need centralized omnichannel campaign orchestration unifying existing connected channels, AI Studio creatives, content schedules, multi-stage approvals, consent-filtered audiences, financial budgets, UTM attribution links, and cross-channel reporting. In parallel, platform-wide consistency demanded reusable pagination/filter/sort/loading primitives across backend and frontend modules plus a zero-Docker-required local DEV email capture workflow and salted HMAC-SHA256 OTP verification for account verification and password reset.

## Decision

1. **Modular `campaigns` Bounded Context:** Implement `apps/backend/app/modules/campaigns/` backed by 13 PostgreSQL `FORCE ROW LEVEL SECURITY` tables (`20261129_0022`) and `ApprovalTargetType.CAMPAIGN` integration rather than duplicating provider adapters or billing logic.
2. **Standardized Query & UI Core:** Standardize backend collection pagination/filtering/allowlist sorting in `app/common/pagination.py` (`page_size` options `10`, `20`, `50`, `100`) and shared React/TypeScript primitives (`@socion/ui` hooks/tables/filters/loaders/forms & `@socion/ts-types/src/common.ts`).
3. **Dual-Mode Local DEV Mail Capture + Cryptographic OTP:** Provide stdlib-only `app/modules/notifications/dev_mail_server.py` (`:1025` / `:8025`) managed by `enterprise.ps1` alongside Docker `mailpit` in DEV (explicitly disabled in QA/PROD overlays and rejected by PROD startup guards), paired with salted HMAC-SHA256 `EmailOtpChallenge` verification committed prior to raising invalid-attempt exceptions.

## Consequences

- Every campaign and collection module shares consistent pagination metadata, SQL injection-safe allowlisted sorting, accessible skeletons/empty/error states, and zero duplicated table logic.
- Both native Windows developers and Docker Compose users inspect real OTP/notification emails on `http://localhost:8025` without leaking secrets or touching external SMTP servers in DEV.
