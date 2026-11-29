# Email Delivery, Local DEV Mail Capture & OTP Verification Guide

**Document ID:** `OPS-MAIL-OTP-032`  
**Core Modules:** `apps/backend/app/common/email.py`, `apps/backend/app/modules/notifications/dev_mail_server.py`, `apps/backend/app/modules/identity/otp_service.py`

---

## 1. Environment-Aware Email Routing

| Environment | `EMAIL_PROVIDER` | SMTP Endpoint | Inspection Inbox / Safety Rule |
| :--- | :--- | :--- | :--- |
| **DEV (Native Windows)** | `local_capture` | `127.0.0.1:1025` | `enterprise.ps1` launches `app.modules.notifications.dev_mail_server` cleanly without Docker (`http://localhost:8025`) |
| **DEV (Docker Compose)** | `local_capture` | `mailpit:1025` | `mailpit` container exposes Mailpit Web Inbox & REST API on `:8025` (`/api/v1/messages`) |
| **QA** | `smtp` | Isolated QA relay | `mailpit` profile disabled in `docker-compose.qa.yml` |
| **PROD** | `smtp` | Verified production ESP | `config.py` startup guard aborts if `EMAIL_PROVIDER=local_capture` or `SMTP_HOST` is `localhost`/`127.0.0.1`/`mailpit` |

---

## 2. Cryptographic OTP Lifecycle & Security Controls

1. **Generation:** 6-digit codes generated strictly via Python `secrets.randbelow(1_000_000)` (zero hardcoded codes).
2. **Storage:** `email_otp_challenges` stores only `salt$hmac_sha256` keyed with server secret (`JWT_SECRET_KEY`) and validates using `hmac.compare_digest`.
3. **Attempt Lock Persistence:** `attempts_count` and `invalidated_at` are committed (`await db.commit()`) prior to raising `422 ValidationException`, preventing session rollback bypasses.
4. **Rate Limits & Cooldown:** Enforces sliding DB window caps, configurable `OTP_RESEND_COOLDOWN_SECONDS`, and Redis rate limiting on `/verify-email/{send,confirm}` and `/password-reset/{request,confirm}`.
5. **Audit Trail Hygiene:** `email_delivery_logs` records recipient, category, template, external Message-ID, status, and sanitized errors while stripping any metadata keys containing `otp` or `secret`.
