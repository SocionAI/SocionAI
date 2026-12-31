# ADR-0037: Modal Auth UX, Email/Mobile OTP, Embedded 15-Day Trial, 80% Intro Promo, Payment Mandates & Strict NO_ROLE RBAC

- **Status:** Accepted
- **Date:** 2026-12-31
- **Scope:** `apps/backend`, `packages/ts-types`, `packages/ui`, `packages/mobile-core`, all 3 web portals, all 6 mobile apps

## Context

SocionAI previously rendered authentication as full-page replacements, lacked SMS/mobile OTP verification, allowed premature sandbox trial activation during checkout initiation, lacked first-time 80% introductory pricing & mandate authorization tracking, cast provider subscription IDs directly to `uuid.UUID` in webhook handling, and lacked an explicit `NO_ROLE` / `APPROVAL_PENDING` read-only lifecycle state.

## Decisions

1. **Popup/Modal Auth UX Over Public Content:** Shared accessible `AuthModal` (web) and `MobileAuthModal` (React Native Android/iOS) open over public landing pages while preserving draft input across mode switches, keyboard focus trap/`Escape`, duplicate-submit locking, and same-origin `next` redirect validation. Backend authentication/RBAC remains strictly authoritative.
2. **Email & Mobile OTP Verification:** Added `SmsAdapterPort` (`SandboxSmsAdapter` in DEV/testing/sandbox, `TwilioSmsAdapter`/`Msg91SmsAdapter` in live environments) with salted HMAC-SHA256 `MobileOtpChallenge`, masked `SmsDeliveryLog`, OTP redaction, partial unique `phone_e164` index, and admin-configurable `verification_policy_configs`. Production startup rejects `sandbox_capture` SMS and `mock` billing.
3. **15-Day Trial Embedded Inside Month 1:** Checkout initiation always stages `PENDING_ACTIVATION` (never `TRIALING`, even in sandbox). The 15-day trial runs **inside Month 1 (Days 0–30)** and activates **only** inside `activate_subscription_from_verified_payment()` after cryptographically verified webhook confirmation passes all 7 rules. Abuse prevention uses HMAC-SHA256 `trial_eligibility_ledger`.
4. **First-Time 80% Introductory Discount:** Authoritative backend `Decimal` (`ROUND_HALF_UP`) calculation applies 80% off Month 1 only (e.g. `₹1,000 → ₹200 + 18% GST = ₹236`), while Cycle #2+ charges 100% full price (`₹1,180`). Single-use enforced via unique constraints on `promotion_redemptions`.
5. **Payment Mandates & Honest EMI:** Mandates (`CARD`, `UPI_AUTOPAY`, `EMANDATE`) start `PENDING` with explicit customer consent hash and activate only via verified webhook with out-of-order and terminal-state guards. Renewal debits cannot exceed `authorized_max_amount`. EMI options are reported only when provider-confirmed (`Stripe` honestly returns empty EMI / no UPI AutoPay).
6. **Strict `NO_ROLE` / `APPROVAL_PENDING` RBAC:** Self-registration forbids privileged roles (`403`). Partner registrations start in `APPROVAL_PENDING` with empty permissions (`NO_ROLE`/`PENDING_APPROVAL`) until approved by an authorized admin with immutable `role_assignment_audits` logging. Self-approval and self-privilege changes are blocked.
7. **Database Isolation & Celery Lifecycle:** Migrations `20261231_0053` and `20261231_0054` apply `FORCE ROW LEVEL SECURITY` (`app.current_organization_id`) on all 9 new tenant-scoped tables. Hourly/daily Celery Beat schedules drive trial expiration, Cycle #2+ renewals, and stale mandate expiration.

## Consequences

- Zero frontend trust for pricing, trials, mandates, or role assignment.
- Sandbox verification is strictly separated from live Razorpay/Stripe/SMS merchant credentials (required externally for QA/PROD activation).
