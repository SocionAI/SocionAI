# Google Business Profile — Verified API Limitations & Deprecations

---

## 1. Discontinued & Unsupported Capabilities (Enforced in Code)

| Capability / Area | Status | Official Limitation / SocionAI Safeguard |
| :--- | :---: | :--- |
| **Google Business Profile Q&A (`qa.read`)** | Unsupported | Discontinued by Google on **November 3, 2025**. Marked `UNSUPPORTED` in `ProviderCapability`; `NEW_QUESTION`/`NEW_ANSWER` webhook notifications rejected cleanly. |
| **Delete Customer Reviews (`reviews.delete`)** | Unsupported | Google GBP API provides no endpoint to delete customer reviews. `DELETE /reviews/{id}` returns `400 UNSUPPORTED_OPERATION` (reporting/appeal must use Google Business UI). |
| **Native Scheduled Local Posts** | Platform Adapter Emulated | Google `localPosts` has no `scheduled_at` parameter. SocionAI Celery Beat handles scheduling safely. |
| **Product Local Posts via `localPosts`** | Unsupported | Product creation requires Merchant Center / Business Profile Merchant tools, not `localPosts`. Product `topicType` returns `400 UNSUPPORTED_OPERATION`. |
| **Updating Unverified / Suspended Locations** | Blocked by Google | Info updates, review replies, local post creation, and media uploads fail with `403 LOCATION_NOT_VERIFIED` until location verification completes. |
| **Unapproved Cloud Project (0 QPM)** | Quota Gated | New Google Cloud projects default to `0 QPM` until Google approves Basic Business Profile API Access (`429 QUOTA_EXCEEDED_0_QPM`). |
| **Google Workspace Admin Disabled** | Access Gated | Requires Google Workspace Admin Console toggle (`403 WORKSPACE_ADMIN_DISABLED`). |
| **No Official Google GBP Sandbox** | N/A | Google offers no official sandbox server; SocionAI isolates dev/test execution via `GoogleBusinessProfileAdapter(sandbox_mode=True)` and `httpx.MockTransport` tests. |
| **Read-Only Location Fields** | Blocked | `name`, `languageCode`, `metadata`, `latlng` cannot be pushed in `updateMask` (`400 INVALID_UPDATE_MASK`). |
| **`specialHours` Prerequisite** | Ordered | Google rejects `specialHours` updates if `regularHours` does not exist (`400 GBP_REGULAR_HOURS_REQUIRED`). |
