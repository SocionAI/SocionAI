# 11 — Outstanding Issues & Blocked Items

1. **E2E Storage Bucket Alignment:** `customer-portal.spec.ts` and `creative-studio.spec.ts` generated-media checks require `E2E_STORAGE_BUCKET` to match the backend's `S3_BUCKET_NAME` (`marketing-platform-media` vs `audit-0123456789ab`, or running via `.\enterprise.ps1 -Action e2e`).
2. **API Rate Limit in Consecutive E2E Runs:** `automation-workflows.spec.ts:257` hit HTTP `429` on `POST /api/v1/businesses` after consecutive runs in the same minute window.
3. **Mobile Native Emulators / Simulators (Blocked):** `adb`, `eas`, `expo` CLI, and macOS Xcode/iOS Simulator are unavailable on this Windows host; native Android/iOS runtime verification and `mobile-app.spec.ts` remain blocked/skipped.
