# ADR-0010: Version-Bound Content Approval Workflow Engine & Zero-Bypass Publishing Gatekeeper

**Status:** Accepted  
**Date:** 2026-11-28  
**Scope:** Prompt 29 — Content Approval Workflows & Team Collaboration  

## Context
Unpublished content spans AI Creative Studio drafts (`AiGeneratedContent` + `AiContentVersion`), omnichannel calendar schedules (`ContentSchedule` + `PublishingTarget`), and legacy per-channel posts (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`). Teams require multi-stage approval workflows (sequential, parallel, conditional, optional/mandatory), delegation without authority chaining, threaded collaboration, and guaranteed protection against unapproved or edited content reaching external publishing APIs.

## Decision
1. Introduce a dedicated in-process modular monolith package (`apps/backend/app/modules/approvals/`) enforcing 10 RLS-isolated tenant tables (`20261125_0019`), extending the unified `Permission` enum rather than creating a second RBAC mechanism, and reusing `PublishingNotification` with strict recipient/business visibility filtering.
2. Bind every `ApprovalInstance` to an explicit `submitted_version_number` and canonical SHA-256 `content_snapshot_hash`, introducing `ContentScheduleRevision` snapshots alongside existing `AiContentVersion` records and invalidating stale approvals on edit/restore.
3. Route all publishing paths—API schedule creation/update/reschedule/retry/resume, distributed Celery worker execution, and legacy channel publish/schedule/retry services—through `approvals.gatekeeper.assert_publishable`, preserving backwards-compatible publishing only when no active workflow applies and no explicit pending/blocked approval status exists.

## Consequences
- Zero possibility of bypassing approval rules or publishing modified content against an older sign-off across API calls or background workers.
- Reserved publishing slots cleanly wait in `PENDING_APPROVAL` and automatically promote to `SCHEDULED` upon final approval of the exact version.
