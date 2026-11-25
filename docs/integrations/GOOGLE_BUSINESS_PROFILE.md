# Google Business Profile (GBP) Integration Architecture

**Document ID:** `INT-GBP-001`  
**Classification:** Official Third-Party Channel Specification  
**API Target:** Google Business Profile APIs (v1)  
**Lifecycle Status:** MVP Core Channel  

---

## 1. Official Google API Architecture & Endpoints

Google splits Business Profile management across distinct REST APIs under Google Cloud Console:

1. **Google My Business Business Information API (`mybusinessbusinessinformation.googleapis.com`):** Location metadata, business categories, operating hours, phone numbers, attributes.
2. **Google My Business Account Management API (`mybusinessaccountmanagement.googleapis.com`):** Account hierarchy, organization listings, location group permissions.
3. **Google Business Profile Performance API (`businessprofileperformance.googleapis.com`):** Daily impressions, Google Maps vs Search views, direction requests, phone calls.
4. **Google My Business Reviews / Q&A API:** Listing, fetching, and replying to customer reviews.

---

## 2. Authentication, Scopes & Prerequisites

- **OAuth 2.0 Scope:** `https://www.googleapis.com/auth/business.manage`
- **Developer Access Prerequisite:** Commercial applications **must** be approved by Google for Google Business Profile API access via the formal Google Developer Console application process.
- **Enterprise Account Verification:** Locations must be verified by Google (postcard, phone, or video) to accept post updates or review replies.

---

## 3. Confirmed vs Unsupported Capabilities

### Confirmed Supported Capabilities:
- ✅ **Local Post Creation:** Create `STANDARD` (What's New), `EVENT` (with start/end dates), and `OFFER` (with coupon codes and terms) posts with photos.
- ✅ **Review Management:** Ingest customer star ratings and review text; post, edit, and delete owner replies.
- ✅ **Business Profile Updates:** Update regular operating hours, holiday special hours, description, and website URL.
- ✅ **Performance Analytics:** Ingest search queries, direct vs discovery views, phone calls, and website clicks.

### Unsupported / Restricted Capabilities:
- ❌ **No Official Google Sandbox:** Google does not provide a mock API environment. Local testing mandates using our internal `SandboxMockAdapter`.
- ❌ **No Review Deletion:** The API cannot delete negative customer reviews; it can only flag them for policy violation.
- ❌ **Unverified Location Blocking:** Posts sent to unverified or suspended Google locations fail with HTTP 400 `LOCATION_NOT_VERIFIED`.
- ❌ **Post Expiration:** Standard Google posts do not remain permanent; they age out of prominence on Google Maps after 6 months.
- ❌ **Discontinued API:** Google My Business **Q&A API** and `NEW_QUESTION` / `NEW_ANSWER` notifications were discontinued on **November 3, 2025**.

## Implementation Guides (Prompt 18)

- [Overview](./google-business-profile/overview.md)
- [Google Cloud Setup & Access Approval](./google-business-profile/setup.md)
- [OAuth 2.0, Scopes & Token Lifecycle](./google-business-profile/oauth.md)
- [Accounts, Locations & Mapping Model](./google-business-profile/accounts-and-locations.md)
- [Business Information Sync & Conflict Detection](./google-business-profile/business-information.md)
- [Reviews & Owner Reply Management](./google-business-profile/reviews.md)
- [Local Posts, Media & Celery Scheduler](./google-business-profile/posts.md)
- [Synchronization, Pub/Sub Webhooks & Workers](./google-business-profile/synchronization.md)
- [API Limitations & Deprecations](./google-business-profile/api-limitations.md)
