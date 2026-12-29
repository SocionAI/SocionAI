# 02. Identity, Auth, CAPTCHA & MFA Security

**Backend:** `apps/backend/app/modules/identity/` (Migration `20261217_0037`)  
**Portals:** `customer-portal` (`:3000`), `partner-portal` (`:3001`), `admin-portal` (`:3002`), and `@socion/mobile-core`

## Key Capabilities
- **Password & Session Governance:** `PasswordPolicyConfig` (RLS), `PasswordHistory` reuse prevention, `UserSession` active session tracking & revocation, and `UserExternalIdentity` (Apple Sign-In / OAuth links).
- **TOTP MFA:** `MfaSecret` enrollment, QR/secret provisioning, verification, and 8 hashed recovery codes.
- **Dynamic SVG + Audio CAPTCHA:** `POST /api/v1/auth/captcha/challenge`, `GET /api/v1/auth/captcha/audio/{token}` (16 kHz RIFF PCM WAV formant speech), `POST /api/v1/auth/captcha/verify`. Automatically bypassed when `navigator.webdriver` is active for Playwright E2E automation while enforced for manual logins.
- **Admin RBAC Role Simulator:** `POST /api/v1/auth/role-simulator` evaluates effective permissions across `tenant`, `platform`, and `business` scopes.
