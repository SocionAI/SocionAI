---
name: mobile-development
description: Guides cross-platform React Native and Expo SDK 52 mobile application engineering, NativeWind styling, secure session storage, push notifications, and offline resilience.
---

# Mobile Application Engineering Skill (React Native + Expo)

## Purpose
Directs cross-platform iOS and Android mobile development for `apps/mobile/`, ensuring native performance, secure token handling, offline caching, and design parity with web portals.

## When to Use
- When developing screens, layouts, or navigation in `apps/mobile/app/` using Expo Router.
- When configuring NativeWind (Tailwind CSS) components for mobile viewports.
- When implementing mobile authentication, push notifications, or deep linking.
- When building camera/video capture, offline draft caching, or direct S3 uploads.

## When Not to Use
- For web portal development (use `frontend-development`).
- For backend API endpoints (use `python-fastapi`).

## Required Documentation References
- [`docs/architecture/APPLICATION_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/APPLICATION_ARCHITECTURE.md)
- [`docs/product/USER_PERSONAS.md`](file:///d:/scratch/Social_Media_Tool/docs/product/USER_PERSONAS.md)
- [`.agents/rules/development.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/development.md)

---

## Step-by-Step Mobile Engineering Workflow

```mermaid
flowchart TD
    REQ["Mobile Feature Request"] --> ROUTE["1. Declare File-Based Route in apps/mobile/app/"]
    ROUTE --> UI["2. Build Responsive Screen with NativeWind (Tailwind)"]
    UI --> OFFLINE["3. Implement Offline-First Caching (MMKV / SQLite)"]
    OFFLINE --> UPLOAD{"Does Feature Upload Media?"}
    UPLOAD -- Yes --> S3_DIRECT["4. Direct-to-S3 Pre-Signed Upload (Zero Backend Streaming)"]
    UPLOAD -- No --> API_SYNC["4. Call FastAPI REST API Client"]
    S3_DIRECT & API_SYNC --> NOTIF["5. Wire Deep Links & Push Notification Handlers"]
    NOTIF --> TEST["6. Execute Mobile Test Suite"]
```

### Technical Standards & Patterns
1. **Expo Router File-Based Navigation:**
   - Tabs and stack layouts configured declaratively under `apps/mobile/app/`.
2. **Direct-to-S3 Pre-Signed Uploads:**
   - Large image and video files captured on mobile must **never** be uploaded as raw multipart binaries to the FastAPI backend.
   - Mobile requests a pre-signed URL (`POST /api/v1/media/presign-upload`), streams directly to S3/MinIO, and sends the resulting asset key to the backend.
3. **Secure Token Storage:**
   - Store sensitive refresh tokens and biometric keys using `expo-secure-store` (Keychain on iOS, Keystore on Android).
   - Use MMKV for non-sensitive local cached feed items and drafts.
4. **Push Notifications & Deep Linking:**
   - Handle review alerts and campaign approval requests via Expo Notifications.
   - Deep link scheme `marketingapp://reviews/{id}` directly launches the review response interface.
5. **Bottom Tab Navigation & Reusable Mobile Fetching:**
   - Primary workflows (Dashboard, Campaigns, Approvals, Inbox, Calendar, Accounts) live cleanly under `apps/mobile/app/(tabs)/` using shared `apiClient.ts` (`paginatedRequest`, `AbortSignal`) and lightweight lazy/infinite list pagination without importing DOM-dependent `@damco/ui`.

## Testing & Quality Gates
- Run mobile tests: `pnpm --filter mobile test`
- Type check: `pnpm --filter mobile type-check`
