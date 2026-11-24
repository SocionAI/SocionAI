# Application Architecture: Web & Mobile Portals

**Document ID:** `ARCH-APP-001`  
**Classification:** Frontend & Mobile Engineering Architecture  
**Applications:** `apps/web-admin`, `apps/web-customer`, `apps/mobile`  

---

## 1. Presentation Tier Overview

```mermaid
flowchart LR
    subgraph Monorepo["Polyglot Monorepo"]
        subgraph Apps["Application Tier"]
            A1["apps/web-admin<br/>Next.js 15 App Router"]
            A2["apps/web-customer<br/>Next.js 15 App Router"]
            A3["apps/mobile<br/>React Native Expo SDK 52"]
        end

        subgraph Shared["Shared Packages"]
            P1["packages/ui<br/>Tailwind v4 + shadcn primitives"]
            P2["packages/ts-types<br/>OpenAPI Generated DTOs"]
            P3["packages/config<br/>ESLint / TSConfig / Prettier"]
        end

        Apps --> Shared
    end

    Apps -->|REST API & WebSocket| API["FastAPI Modular Monolith"]
```

---

## 2. Customer Web Application (`apps/web-customer`)

### 2.1 Technology Stack & Conventions
- **Framework:** Next.js 15 (React 19, TypeScript strict mode).
- **Routing:** App Router (`src/app/`) with route groups for marketing workspace, calendar, reputation, and settings.
- **Data Hydration Strategy:**
  - *Server Components (RSC):* Initial page loads fetch metadata and server-rendered layout shells.
  - *Client State:* TanStack Query (`@tanstack/react-query`) handles optimistic post creation, real-time polling of publish status, and caching.
  - *Local UI State:* Zustand stores for post composer drafting, active location selectors, and drawer state.

### 2.2 Key User Interface Workflows
1. **Interactive Omnichannel Post Composer:** Platform preview switcher (GBP, Meta, LinkedIn, X) with real-time character counting, hashtag recommendations, and media cropping.
2. **Master Drag-and-Drop Content Calendar:** Monthly/weekly view of scheduled, published, and draft posts across all channels.
3. **Reputation Management Inbox:** Unified stream of customer reviews with filter toggles (1-5 stars, response status) and inline AI response drafting.

---

## 3. Enterprise Admin Web Application (`apps/web-admin`)

### 3.1 Purpose & Target Users
Dedicated portal for platform operators and enterprise compliance administrators:
- **Tenant Management:** Provisioning tenants, setting tier limits, locking suspended accounts.
- **AI Budget & Provider Controls:** Monitoring global LLM token consumption, setting tenant spending caps, configuring provider fallbacks.
- **Audit Log Explorer:** Searching immutable platform event logs by user, action, and timestamp.
- **System Health Monitor:** Real-time visibility into Celery worker queue latencies and error rates.

---

## 4. Cross-Platform Mobile Application (`apps/mobile`)

### 4.1 Technology Stack
- **Framework:** React Native with Expo SDK 52 (Expo Router).
- **Styling:** NativeWind (Tailwind CSS for React Native), maintaining visual parity with web portals.
- **Storage:** MMKV for lightning-fast key-value storage of cached drafts and offline session tokens.
- **Push Notifications:** Expo Push Notifications integrated with backend Celery review sync triggers.

### 4.2 Core Mobile Features
- On-the-go review notifications: View review ➔ tap "AI Draft" ➔ edit ➔ tap "Publish Reply".
- Quick photo/video capture and immediate multi-channel scheduling.
- Real-time notification stream for pending campaign approval requests.
