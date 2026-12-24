# 04. Partner & Vendor Portal

**Portal:** `apps/partner-portal` (`:3002`)  
**Mobile:** `apps/partner-android-app`, `apps/partner-ios-app` (`PartnerMobileApp`)  
**Backend:** `apps/backend/app/modules/engagement/`

## Key Capabilities
- **Partner KYC Onboarding:** Submit and track verification documents (`/api/v1/engagement/partner/verification-docs`).
- **Directory NAP Sync:** Manage multi-directory business Name/Address/Phone listings (`/api/v1/engagement/directories`).
- **Staff Availability & Bookings:** Configure weekly staff availability rules (`/api/v1/engagement/availability`) and inspect booking schedules.
- **Partner Payouts & Security:** View partner payout ledger (`/api/v1/engagement/partner/payouts`), enroll/verify TOTP MFA, and manage active sessions.
