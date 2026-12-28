# 06 — Security, Auth & Multi-Tenant Isolation Audit

## Verified Controls
- **PostgreSQL RLS & Role Safety:** `pytest` security/isolation suite (`test_tenant_isolation.py`, `test_database_role_safety.py`, `test_security_stabilization.py`, `test_identity_auth.py`) passed **77/77** tests. Application connects as non-superuser `socionai_app` role (`assert_application_database_role` in `app/main.py` lifespan).
- **Encryption at Rest (`AES-256-GCM`):** Verified real `cryptography.hazmat.primitives.ciphers.aead.AESGCM` usage in `apps/backend/app/core/security.py` (lines 17, 58, 87) — not mocked.
- **SSRF Protection:** Verified IP/metadata blocking including `169.254.169.254` in `apps/backend/app/core/ssrf.py`.
- **Cookie Sessions & Logout:** Verified real cookie login, reload persistence, and logout in `cookie-portal-workflows.spec.ts` (2/2 passed for Admin and Customer). Added `/api/v1/auth/me` hydration and `/api/v1/auth/logout` call to `PartnerPortalShell.tsx`.
- **CAPTCHA & MFA:** Verified dynamic SVG + audio CAPTCHA challenge (`POST /api/v1/auth/captcha/challenge [200]`) and TOTP MFA gating in Partner Portal.

## Recommendations
- Rebuild `marketing_platform_partner_portal` Docker container so production/DEV container serves the updated `PartnerPortalShell.tsx` session hydration & logout fix.
- Update legacy `"SocionAI"` assertions in `tests/e2e/playwright/theme-persistence.spec.ts` to `"SocionAI"`.
