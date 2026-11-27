# API Architecture & Contract Standards

**Document ID:** `ARCH-API-001`  
**Classification:** Backend RESTful Interface & Communication Specification  
**Framework:** FastAPI + OpenAPI 3.1 + Pydantic v2  

---

## 1. REST API Design Principles

1. **Strict Versioning:** All public endpoints reside under `/api/v1/`. Breaking changes mandate a major version increment (`/api/v2/`).
2. **Resource-Oriented URI Design:** Clean, noun-based RESTful resources:
   - `GET /api/v1/publishing/posts`
   - `POST /api/v1/publishing/posts`
   - `GET /api/v1/publishing/posts/{id}`
   - `PATCH /api/v1/publishing/posts/{id}`
   - `DELETE /api/v1/publishing/posts/{id}`
3. **Stateless Authentication:** Bearer JWT tokens in the `Authorization` header.
4. **Idempotency Support:** High-impact mutation endpoints (`POST /api/v1/publishing/posts`) require an `Idempotency-Key: <UUID>` header to prevent duplicate execution during network retries.

---

## 2. Standardized Response Envelope

All API endpoints return JSON payloads conforming to a standardized response contract:

### 2.1 Success Response Envelope
```json
{
  "success": true,
  "data": {
    "id": "e2f7b8a1-3c4d-4e5f-a6b7-8c9d0e1f2a3b",
    "status": "SCHEDULED",
    "scheduled_at": "2026-12-01T14:00:00Z"
  },
  "meta": {
    "request_id": "req_01HP8X2ABC...",
    "timestamp": "2026-11-24T21:40:00Z"
  }
}
```

### 2.2 Error Response Envelope (RFC 7807 Aligned)
```json
{
  "success": false,
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Monthly AI token budget has been exhausted for this tenant.",
    "details": [
      {
        "field": "prompt",
        "issue": "Tenant token cap reached (Limit: 500,000, Consumed: 500,210)"
      }
    ]
  },
  "meta": {
    "request_id": "req_01HP8X2DEF...",
    "timestamp": "2026-11-24T21:40:05Z"
  }
}
```

---

## 3. Core API Endpoint Catalog

```mermaid
flowchart TD
    subgraph API_V1["/api/v1/ Endpoints"]
        AUTH["/auth/*<br/>login, refresh, logout, me"]
        TEN["/tenancy/*<br/>tenants, organizations, businesses, locations"]
        CHAN["/channels/*<br/>providers, authorize, callback, accounts"]
        PUB["/publishing/*<br/>posts, media, calendar, approvals"]
        REP["/reputation/*<br/>reviews, replies, sentiment, sync"]
        AI["/ai/*<br/>generate-copy, generate-image, prompts, usage"]
        ANLY["/analytics/*<br/>overview, channels, attribution"]
        BILL["/billing/*<br/>subscription, plans, invoices, portal"]
    end
```

---

## 4. Rate Limiting & Abuse Prevention

- Rate limits are enforced at the API Gateway using a **Redis Token Bucket** algorithm.
- **Standard User Tiers:** 120 requests / minute.
- **Public Auth Endpoints (`/auth/login`):** 5 requests / minute per IP (brute-force defense).
- Exceeded limits return HTTP status code `429 Too Many Requests` with a `Retry-After: <seconds>` header.

---

## 5. LinkedIn Integration Endpoint Surface (`/api/v1/integrations/linkedin/*`)

Mounted inside the modular monolith API router (`apps/backend/app/modules/integrations/linkedin/router.py`), enforcing Prompt 14/16 RBAC, Prompt 17 OAuth/Vault/Webhook reuse, and Prompt 11 `StandardResponseEnvelope`:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize`, `POST /oauth/callback`
- `POST /discover`, `GET /members`, `GET /organizations`
- `GET /mappings`, `POST /mappings`, `DELETE /mappings/{mapping_id}`
- `POST /media/presign-upload`, `GET /posts`, `POST /posts`, `PATCH /posts/{post_id}`, `POST /posts/{post_id}/schedule`, `POST /posts/{post_id}/publish`, `DELETE /posts/{post_id}`
- `POST /comments/sync`, `GET /comments`, `POST /comments/{comment_id}/reply`, `DELETE /comments/{comment_id}`
- `POST /analytics/sync`, `GET /analytics/snapshots`, `POST /sync`, `GET /sync-logs`
- `GET /webhooks` (LinkedIn `challengeCode` HMAC JSON handshake) & `POST /webhooks` (`X-LI-Signature` verified ingestion)

---

## 6. X (Twitter) API v2 Integration Endpoint Surface (`/api/v1/integrations/x/*`)

Mounted inside the modular monolith API router (`apps/backend/app/modules/integrations/x/router.py`), enforcing Prompt 14/16 RBAC, Prompt 17 OAuth 2.0 PKCE + AES-GCM BYOK Vault reuse, and Prompt 11 `StandardResponseEnvelope`:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize`, `POST /oauth/callback`, `PUT /connections/{connection_id}/byok`
- `POST /accounts/discover`, `GET /accounts`, `PATCH /accounts/{x_account_db_id}/sync-policy`
- `GET /mappings`, `POST /mappings`, `DELETE /mappings/{mapping_id}`
- `POST /media/presign-upload`, `POST /media/register`
- `GET /posts`, `POST /posts`, `PATCH /posts/{post_id}`, `POST /posts/{post_id}/schedule`, `POST /posts/{post_id}/publish`, `POST /posts/{post_id}/retry`, `DELETE /posts/{post_id}`
- `POST /mentions/sync`, `GET /mentions`, `GET /conversations/{conversation_id}`, `POST /mentions/{mention_id}/reply`
- `POST`/`DELETE /tweets/{tweet_id}/like`, `POST`/`DELETE /tweets/{tweet_id}/repost`
- `POST /search/recent`, `POST /search/monitors`, `GET /search/monitors`, `POST /search/monitors/{monitor_id}/run`, `DELETE /search/monitors/{monitor_id}`
- `POST /analytics/sync`, `GET /analytics`, `GET /sync-logs`
- `GET /webhooks` (`crc_token` Base64 HMAC-SHA256 `response_token`) & `POST /webhooks` (`X-Twitter-Webhooks-Signature` verified ingestion)
