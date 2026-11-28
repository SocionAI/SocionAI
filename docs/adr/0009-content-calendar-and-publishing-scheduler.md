# ADR-0009: Omnichannel Content Calendar & Independent Multi-Target Publishing Scheduler

- **Status:** Accepted  
- **Date:** 2026-11-28  
- **Relates To:** `docs/publishing/README.md`, `AGENTS.md §4`, `ADR-0003`, `ADR-0004`, `ADR-0008`  

---

## 1. Context
Prompts 18–24 delivered 7 vertical social, local listing, video, and customer messaging integrations (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`). Each integration implemented verified OAuth token vaults, API clients, and sandbox adapters, while Prompt 27 delivered the AI Creative Studio (`ai_engine`). Users needed a unified Content Calendar and Scheduling control plane to compose once, customize per network, schedule across timezones, execute reliably without cross-channel coupling, and monitor queue/history outcomes.

---

## 2. Decisions
1. **Master Schedule + Independent `PublishingTarget` Fan-Out:** A single `ContentSchedule` spawns N independent `PublishingTarget` rows rather than treating multi-platform publishing as a monolithic transaction. One platform failing (e.g., Instagram rate limit) never rolls back or marks sibling platforms (`Facebook`, `LinkedIn`) failed, rolling up cleanly to `PARTIALLY_PUBLISHED`.
2. **Strict Adapter Delegation Without Duplication:** `PublishingAdapterRegistry` delegates OAuth token decryption, API requests, rate limiting, and circuit breaking exclusively to existing public integration service methods (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`), with targeted S3 staging bridges added to `youtube/service.py` (`stage_upload_session_from_s3`) and `pinterest/service.py` (`stage_media_upload_from_s3`). Cross-module database reads for AI drafts/media, business timezones, and tenancy memberships strictly use public service contracts (`ai_service`, `business_service`, `tenancy_service`).
3. **Canonical UTC Storage + IANA `ZoneInfo` Safety:** Schedules store UTC timestamps alongside explicit IANA timezone names (defaulting Branch -> Business -> Org -> `UTC`), rejecting nonexistent spring-forward DST wall times and warning on fall-back folds.
4. **Concurrency Safety & Pre-Retry Reconciliation:** Celery Beat sweeps `publishing` queue every 60s; execution holds both Redis `SET NX PX` locks and PostgreSQL `FOR UPDATE SKIP LOCKED` row locks, invoking `adapter.reconcile()` prior to retry whenever upstream state is `ambiguous_provider_state` to eliminate duplicate posts.
5. **WhatsApp Policy Separation:** Scheduled WhatsApp dispatches strictly enforce Meta `APPROVED` templates and `OPTED_IN` recipient consent, blocking unapproved promotional blasts pre-flight and server-side.

---

## 3. Consequences
- Zero duplication of OAuth, AES-256-GCM vault logic, or third-party HTTP clients.
- Safe scaling across distributed Celery workers without duplicate publications.
- Approval workflows, campaign management, and unified inbox remain intentionally excluded from Prompt 28 scope.
