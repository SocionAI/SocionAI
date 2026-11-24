# LinkedIn Integration Architecture

**Document ID:** `INT-LINK-001`  
**Classification:** Official Third-Party Channel Specification  
**API Target:** LinkedIn Community Management API & Share API (`/rest/`)  
**Lifecycle Status:** MVP Core Channel  

---

## 1. LinkedIn API Overview

LinkedIn utilizes a versioned REST API (`https://api.linkedin.com/rest/`) to manage professional brand presence for both **Organization Pages** (Company Pages) and **Member Profiles** (Personal Thought-Leadership).

---

## 2. OAuth 2.0 Scopes & Developer Tiers

- **OAuth Authorization Endpoint:** `https://www.linkedin.com/oauth/v2/authorization`
- **Token Endpoint:** `https://www.linkedin.com/oauth/v2/accessToken`
- **Required Scopes:**
  - `w_organization_social`: Publish updates, photos, and videos on behalf of an Organization Page.
  - `r_organization_social`: Retrieve posts, comments, impressions, and engagement metrics for an Organization.
  - `rw_organization_admin`: Verify administrative privileges on target company pages.
  - `w_member_social`: Publish personal thought-leadership articles and updates for individual executives.
- **Developer Approval:** Accessing organization management endpoints requires application approval under the **LinkedIn Marketing Developer Platform (MDP)**.

---

## 3. Two-Step Media Upload & Publishing Protocol

LinkedIn mandates a 3-step asynchronous asset registration handshake:

```mermaid
sequenceDiagram
    autonumber
    participant App as Celery Publishing Worker
    participant LI as LinkedIn REST API

    App->>LI: POST /rest/images?action=initializeUpload (Owner URN, File Size)
    LI-->>App: uploadUrl & image URN (e.g. urn:li:image:C56...)
    App->>LI: PUT to uploadUrl with raw binary payload
    App->>LI: POST /rest/posts (author URN, commentary, media URN)
    LI-->>App: HTTP 201 Created (Post URN: urn:li:share:712...)
```

---

## 4. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Publish rich-text commentary with line breaks and external URL previews.
- ✅ Publish single images, multi-image albums, and uploaded MP4 videos.
- ✅ Retrieve organization analytics (impressions, unique visitors, clicks, reactions).
- ✅ Ingest post comments and publish official company replies.

### Unsupported Capabilities:
- ❌ **No Native Scheduled Posts:** LinkedIn does not accept a future `scheduled_at` parameter via API; our internal Celery scheduler holds the post until the target timestamp.
- ❌ **No Private InMail / Messaging:** The Community Management API does not provide access to private member InMails or private corporate message boxes.
