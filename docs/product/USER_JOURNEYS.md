# User Journeys & End-to-End Operational Flows

**Document ID:** `USER-JRN-001`  
**Classification:** User Experience & Lifecycle Flows  
**Target Workflows:** Onboarding, Publishing, Reputation, Agency Client Management  

---

## 1. Journey 1: Omnichannel Campaign Creation & AI Publishing (MVP)

**Persona:** Agency Alex / Corporate Chloe  
**Goal:** Create a 5-channel promotional campaign with AI copy variants and schedule it for optimal reach.

```mermaid
sequenceDiagram
    autonumber
    actor User as Marketer (Web Customer)
    participant UI as Post Composer
    participant API as FastAPI Backend
    participant AI as AI Engine Module
    participant Q as Celery Queue
    participant Chan as Channel Adapters (GBP, Meta, LinkedIn, X)

    User->>UI: Selects target channels & inputs campaign topic ("Summer Special")
    UI->>API: POST /api/v1/ai/generate-content (Topic, Brand Voice)
    API->>AI: Evaluate prompt & execute LLM generation
    AI-->>API: 3 Brand-compliant post variants tailored by network
    API-->>UI: Display generated copy variants with preview mockups
    User->>UI: Selects Variant 2, uploads promotional banner image, sets Schedule Time
    User->>UI: Clicks "Schedule Campaign"
    UI->>API: POST /api/v1/publishing/posts (Payload, Media, ScheduleTime)
    API->>API: Validate tenant quotas & persist Post (Status: SCHEDULED)
    API-->>UI: Confirmation notification ("Campaign Scheduled")
    
    Note over API,Q: At due timestamp (UTC)
    API->>Q: Enqueue publishing task to 'publishing' queue
    Q->>Chan: Worker calls ChannelAdapter.publish_post() for each network
    Chan-->>API: Receive platform Post IDs and live permalinks
    API->>API: Update Post status to PUBLISHED & record audit log
```

---

## 2. Journey 2: Automated Reputation Management & Review Response

**Persona:** Store Manager Sam (Mobile App) / Agency Alex (Web App)  
**Goal:** Identify a 2-star Google review, analyze sentiment, generate an empathetic reply, approve and post it.

```mermaid
sequenceDiagram
    autonumber
    participant Google as Google Business Profile API
    participant Worker as Celery Review Sync Worker
    participant DB as PostgreSQL (RLS)
    participant AI as AI Sentiment Engine
    actor User as Store Manager (Mobile)
    participant App as Expo Mobile App

    Worker->>Google: Polls GBP Reviews API (every 2 hours)
    Google-->>Worker: New 2-star review ("Order was 40 minutes late!")
    Worker->>DB: Upsert review record (Status: PENDING_REPLY)
    Worker->>AI: Analyze sentiment & request draft reply
    AI-->>Worker: Empathy draft ("We sincerely apologize for the delay...")
    Worker->>DB: Save draft reply & trigger Push Notification
    App-->>User: Push Alert: "New 2-star review received at Downtown Branch"
    User->>App: Opens review alert & reviews AI proposed draft
    User->>App: Makes minor edit & taps "Approve & Post Reply"
    App->>Worker: POST /api/v1/reputation/reviews/{id}/reply
    Worker->>Google: Submit reply via GBP API
    Google-->>Worker: HTTP 200 OK
    Worker->>DB: Update review status to REPLIED
    App-->>User: Visual success confirmation
```

---

## 3. Journey 3: Agency Multi-Client Onboarding

**Persona:** Agency Alex (Agency Owner)  
**Goal:** Onboard a new client brand, create client business locations, and invite client reviewers.

1. **Agency Workspace Initialization:** Agency Alex navigates to `Agency Portal ➔ Clients ➔ Add New Client`.
2. **Entity Creation:** Alex enters "Bella Trattoria", uploads client brand assets, selects primary industry ("Hospitality / Dining"), and sets brand voice ("Warm, authentic Italian, hospitable").
3. **Channel Authorization:** Alex clicks "Connect Google Business Profile". The platform redirects to Google OAuth consent screen, where client locations are selected and imported.
4. **Team Invitation:** Alex invites the client's store owner as a `Reviewer` role with permissions restricted exclusively to the "Bella Trattoria" business entity.
5. **Sandbox Verification:** Before going live, Alex flips the location toggle to "Sandbox Test", generating a test post to preview the end-to-end client approval experience.
