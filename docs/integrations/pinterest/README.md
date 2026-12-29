# Pinterest API v5 Integration

## Overview

This module integrates the SocionAI Business Growth & Marketing Automation Platform with the Pinterest API v5. It provides secure OAuth 2.0 account connection, board and pin management, analytics reporting, and scheduled pin publishing through the SocionAI content pipeline.

> [!IMPORTANT]
> Pinterest API v5 uses **polling-only sync** (no organic push webhooks), **comma-separated OAuth scopes**, and **continuous rotating refresh tokens**. Each refresh call issues a new refresh token that must be persisted immediately.

---

## Supported Capabilities

| Capability | Supported | Notes |
|---|---|---|
| OAuth 2.0 (PKCE) | ✅ | Authorization Code + PKCE |
| Account discovery | ✅ | Via `/v5/user_account` |
| Board listing | ✅ | Paginated with bookmark cursor |
| Board creation | ✅ | Standard + Standard Access |
| Board metadata update | ✅ | PATCH `/v5/boards/{id}` |
| Image Pins | ✅ | JPEG/PNG via S3 staging + base64 |
| Video Pins | ✅ | 3-step: register → S3 → poll |
| Carousel Pins (2–5 items) | ✅ | CAROUSEL media source type |
| SocionAI-managed scheduling | ✅ | Celery dispatch at UTC time |
| Account analytics | ✅ | Business Account required, 90-day max |
| Pin analytics | ✅ | Per-pin metrics |
| Board analytics (derived) | ✅ | Rollup from pin analytics (capped at 20 pins) |
| Polling sync (600s interval) | ✅ | Bookmark cursor pagination |
| Approval workflow | ✅ | Draft → Approved → Published |
| Comments | ❌ | Not in Pinterest API v5 |
| Messaging | ❌ | Not in Pinterest API v5 |
| Organic push webhooks | ❌ | Lead Ads only; organic not supported |
| Native post scheduling | ❌ | No `publish_at` param in API |
| Native board analytics | ❌ | No `/v5/boards/{id}/analytics` |
| GIF uploads | ❌ | Not supported by media registration |

---

## Unsupported Operations

The following are explicitly guarded by `raise_unsupported_pinterest_operation()` and return HTTP 422:

| Operation Key | Reason |
|---|---|
| `comments` | Pinterest API v5 has no public comment endpoint for organic content |
| `messaging` | Not available in Pinterest API v5 |
| `organic_webhooks` | Only Lead Ads webhooks exist; no organic pin/board events |
| `native_scheduling` | API does not accept future `publish_at`; SocionAI Celery handles dispatch |
| `native_board_analytics` | No `/v5/boards/{id}/analytics` endpoint; SocionAI derives from pin rollup |

---

## OAuth Flow

### Standard Authorization Code + PKCE Flow

1. Customer clicks **Connect Pinterest** in the SocionAI portal.
2. SocionAI generates PKCE challenge and stores state in Redis.
3. Customer is redirected to `https://www.pinterest.com/oauth/` with:
   - `response_type=code`
   - `client_id=<PINTEREST_APP_ID>`
   - `redirect_uri=<callback>`
   - `scope=boards:read,boards:write,pins:read,pins:write,user_accounts:read,analytics:read` *(comma-separated)*
   - `state=<csrf_state>`
   - `code_challenge=<pkce_challenge>`
   - `code_challenge_method=S256`
4. Pinterest redirects back to SocionAI with `code`.
5. SocionAI exchanges `code` for `access_token` + `refresh_token` via `POST /v5/oauth/token` using HTTP Basic Auth (`client_id:client_secret`).
6. Tokens encrypted with AES-256-GCM (unique IV per write) and stored in the token vault.
7. Account profile discovered via `GET /v5/user_account`.
8. Customer maps account to a SocionAI business.

### Rotating Refresh Tokens (Continuous Refresh)

Pinterest issues a **new refresh token on every refresh call** when `continuous_refresh=true`. The new refresh token **must be persisted immediately** to the token vault — otherwise, the original token is invalidated and re-authentication is required.

```python
# Token refresh pattern (see service._get_valid_access_token)
result = await client.refresh_access_token(
    refresh_token=current_refresh_token,
    continuous_refresh=True,  # Required
)
# Persist BOTH new tokens immediately
await token_vault.store_credentials(
    connection_id=account.connection_id,
    access_token=result["access_token"],
    refresh_token=result["refresh_token"],  # New rotated token
)
```

---

## Video Upload (3-Step Process)

Pinterest video upload requires three API calls:

**Step 1 — Register Media:**
```
POST /v5/media
Authorization: Bearer <access_token>
Body: { "media_type": "video" }
Response: { "media_id": "...", "upload_url": "...", "upload_parameters": {...} }
```

**Step 2 — Upload to S3 (unauthenticated):**
```
POST <upload_url>   ← AWS S3 presigned POST URL
# NO Authorization header — S3 rejects Bearer tokens
Content-Type: multipart/form-data
Fields: { ...upload_parameters, "file": <video_bytes> }
```

**Step 3 — Poll Processing Status:**
```
GET /v5/media/<media_id>
Authorization: Bearer <access_token>
# Poll until status == "succeeded" or "failed"
```

> [!WARNING]
> Step 2 (S3 upload) must NOT include the `Authorization: Bearer` header. The `PinterestHttpClient.upload_media_to_s3_presigned()` method deliberately omits it.

---

## Analytics Constraints

| Constraint | Details |
|---|---|
| Account type required | Business Account (PINNER accounts rejected with API error) |
| Maximum window | 90 days per query |
| Board analytics | No native endpoint; SocionAI derives rollup by aggregating up to 20 pins per board |
| Metric availability | Some metrics unavailable for Trial apps; returned in `unavailable_metrics_json` |
| `app_type` filter | ALL / MOBILE / TABLET / WEB |
| Data latency | Typically 48–72 hours |

---

## Rate Limits

| Limit Type | Value |
|---|---|
| Per-user request rate | 100 req/s |
| Org read quota | 1,000 req/min |
| Org write quota | 100 req/min |
| Analytics quota | 60 req/min |
| Trial write cap | ~300 writes/day |
| Trial read cap | ~1,000 reads/day |

Rate limit headers: `x-ratelimit-limit`, `x-ratelimit-remaining`, `x-ratelimit-reset`, `retry-after`.

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `PINTEREST_APP_ID` | Pinterest application client ID | — |
| `PINTEREST_APP_SECRET` | Pinterest application client secret | — |
| `PINTEREST_API_BASE_URL` | Live API base URL | `https://api.pinterest.com/v5` |
| `PINTEREST_SANDBOX_API_BASE_URL` | Sandbox base URL | `https://api-sandbox.pinterest.com/v5` |
| `PINTEREST_OAUTH_AUTHORIZE_URL` | OAuth authorize URL | `https://www.pinterest.com/oauth/` |
| `PINTEREST_ACCESS_TIER` | `TRIAL` or `STANDARD` | `TRIAL` |
| `PINTEREST_CONTINUOUS_REFRESH` | Rotate refresh token on every refresh | `true` |
| `PINTEREST_SANDBOX_SCENARIO` | Sandbox test scenario | `default` |
| `PINTEREST_DEFAULT_SYNC_INTERVAL_SECONDS` | Polling interval | `600` |

---

## Module Structure

```
apps/backend/app/modules/integrations/pinterest/
├── __init__.py
├── adapter.py        # PinterestAdapter (IntegrationProviderAdapterPort)
├── client.py         # PinterestHttpClient (async httpx)
├── models.py         # SQLAlchemy ORM models (8 tables, all with RLS)
├── router.py         # FastAPI endpoints (/api/v1/integrations/pinterest/*)
├── schemas.py        # Pydantic v2 request/response DTOs
├── service.py        # Domain service layer
├── tasks.py          # Celery tasks (publishing sweep + sync sweep)
└── validators.py     # Field validation rules + SSRF guards
```

---

## Trial vs Standard Access

| Feature | Trial Access | Standard Access |
|---|---|---|
| Write operations | ~300/day | Full quota |
| Analytics | Business Account only | Business Account only |
| Board privacy | PINNER/creator boards | All privacy types |
| App review required | No | Yes (via Pinterest Developer portal) |
| Board types | Creator-eligible only | All types |

> [!TIP]
> Set `PINTEREST_ACCESS_TIER=TRIAL` in development. The service layer enforces `is_trial_restricted=True` on pins created under Trial constraints.

---

## Celery Tasks

| Task | Queue | Schedule | Description |
|---|---|---|---|
| `run_pinterest_publishing_sweep_task` | `publishing` | Every 60s | Dispatch due scheduled pins across all orgs |
| `run_pinterest_sync_sweep_task` | `sync` | Every 600s | Poll boards and sync account data |
| `dispatch_org_pinterest_pins_task` | `publishing` | Per org | Publish approved pins for a single org |
| `sync_org_pinterest_accounts_task` | `sync` | Per org | Sync boards, pins, and analytics for a single org |

---

## Related Files

- Backend models: [`apps/backend/app/modules/integrations/pinterest/models.py`](file:///d:/GitHub/rakshakar/SocionAI/apps/backend/app/modules/integrations/pinterest/models.py)
- API router: [`apps/backend/app/modules/integrations/pinterest/router.py`](file:///d:/GitHub/rakshakar/SocionAI/apps/backend/app/modules/integrations/pinterest/router.py)
- Frontend panel: [`apps/web-customer/src/components/PinterestPanel.tsx`](file:///d:/GitHub/rakshakar/SocionAI/apps/web-customer/src/components/PinterestPanel.tsx)
- API Capabilities: [`docs/integrations/pinterest/api-capabilities.md`](file:///d:/GitHub/rakshakar/SocionAI/docs/integrations/pinterest/api-capabilities.md)
- ADR: [`docs/architecture/ARCHITECTURE_DECISIONS.md`](file:///d:/GitHub/rakshakar/SocionAI/docs/architecture/ARCHITECTURE_DECISIONS.md)
