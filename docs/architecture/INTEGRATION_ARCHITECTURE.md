# Integration Architecture: Unified Channel Adapter Framework

**Document ID:** `ARCH-INT-001`  
**Classification:** Third-Party Omnichannel Integration Architecture  
**Target Networks:** GBP, Meta, LinkedIn, X, WhatsApp, Google Ads, GA4  

---

## 1. Unified Channel Adapter Pattern

To insulate core business logic from third-party API variations and breaking changes, all channel operations are accessed exclusively through an abstract port interface:

```mermaid
classDiagram
    class ChannelAdapterPort {
        <<interface>>
        +authorize_url(state) str
        +exchange_code(code) TokenBundle
        +refresh_token(refresh_token) TokenBundle
        +publish_post(post_payload) PublishResult
        +fetch_reviews(location_id, since) List~ReviewDTO~
        +post_review_reply(review_id, reply_text) bool
        +fetch_metrics(account_id, date_range) MetricsDTO
    }

    class GoogleBusinessProfileAdapter {
        +publish_post()
        +fetch_reviews()
        +post_review_reply()
    }

    class MetaChannelAdapter {
        +publish_post()
        +fetch_reviews()
    }

    class LinkedInChannelAdapter {
        +publish_post()
        +fetch_metrics()
    }

    class XPlatformAdapter {
        +publish_post()
    }

    class SandboxMockAdapter {
        +publish_post()
        +fetch_reviews()
        +post_review_reply()
        +fetch_metrics()
    }

    ChannelAdapterPort <|.. GoogleBusinessProfileAdapter
    ChannelAdapterPort <|.. MetaChannelAdapter
    ChannelAdapterPort <|.. LinkedInChannelAdapter
    ChannelAdapterPort <|.. XPlatformAdapter
    ChannelAdapterPort <|.. SandboxMockAdapter
```

---

## 2. Inbound Webhook Ingestion Pipeline

External events (e.g., incoming WhatsApp messages, Facebook comments, GBP new review alerts) are received via asynchronous webhooks:

```mermaid
sequenceDiagram
    autonumber
    actor Meta as Meta / Google Webhook
    participant GW as FastAPI Webhook Ingress
    participant Val as Signature Validator
    participant Q as Redis / Celery Webhook Queue
    participant Worker as Webhook Processing Worker
    participant DB as PostgreSQL (RLS)

    Meta->>GW: POST /api/v1/channels/{provider}/webhooks
    GW->>Val: Validate cryptographic signature (HMAC-SHA256)
    alt Invalid Signature
        Val-->>GW: Verification Failed
        GW-->>Meta: HTTP 403 Forbidden
    else Valid Signature
        Val-->>GW: Verified
        GW->>Q: Enqueue raw event payload to 'webhooks' queue
        GW-->>Meta: HTTP 200 OK (Immediate acknowledge < 500ms)
    end
    
    Q->>Worker: Consume raw webhook event
    Worker->>DB: Process event & update review/message state
```

---

## 3. Resilience, Circuit Breakers & Backoff

1. **Exponential Backoff with Jitter:** Outbound API calls encountering transient errors (HTTP 429, 500, 502, 503) retry using:
   $$t_{retry} = 2^{attempt} + \text{uniform}(0, 1)$$
2. **Circuit Breaker State Machine:**
   - *Closed:* Normal operation; all outbound calls permitted.
   - *Open:* If failure rate exceeds 50% over a 2-minute rolling window, trip circuit. Outbound calls fail immediately with cached/sandbox fallback.
   - *Half-Open:* After 60 seconds, allow canary requests through to verify remote service recovery.


## Browser return completion

The customer /integrations/callback page correlates a short-lived initiation
record, restores its protected-cookie identity and completes through the protected
JSON POST callback. It never exposes a public tenant-state lookup. See
[ADR-0017](../adr/0017-authenticated-browser-oauth-returns.md). Live provider
configuration remains separately verified; sandbox success is insufficient.
