# Content Approval Workflows & Team Collaboration Architecture (Prompt 29)

> **Module Path:** `apps/backend/app/modules/approvals/`  
> **API Prefix:** `/api/v1/approvals`  
> **Database Migration:** `20261125_0019_content_approvals_collaboration_schema.py` (PostgreSQL 16 + `ENABLE` & `FORCE ROW LEVEL SECURITY`)  
> **UI Module:** `apps/web-customer/src/components/approvals/` (`ApprovalsPanel`, `ContentReviewDrawer`, `WorkflowBuilderView`, `DelegationsView`)

---

## 1. Architectural Invariants & Zero-Bypass Guarantee

1. **Critical Business Rule:** Content governed by an active approval workflow—or explicitly in `PENDING_APPROVAL`, `IN_REVIEW`, `REVISION_REQUESTED`, `REJECTED`, `WITHDRAWN`, `CANCELLED`, `EXPIRED`, or `INVALIDATED` state—can **never** be published through immediate publish calls, calendar scheduling/rescheduling, target resume/retry endpoints, distributed Celery publishing workers, or legacy native channel publish paths until all mandatory approval stages succeed for the exact current version.
2. **Version-Bound Approval Digest:** Every `ApprovalInstance` records `submitted_version_number` and a canonical SHA-256 `content_snapshot_hash` over title, body copy, hashtags, link URL, media attachments, and target platform payloads (`ContentScheduleRevision` or `AiContentVersion`). Any post-submission edit or version restore bumps the content version and automatically invalidates active/prior approvals, preventing stale approval sign-offs.
3. **Reuse Without Duplication:** Reuses `Organization`, `OrganizationMembership`, `Team`, `TeamMembership`, `Business`, `BusinessLocation`, `BusinessMemberAssignment`, `Permission` (`ROLE_PERMISSIONS` + `BUSINESS_ROLE_PERMISSIONS`), `check_entitlement`, `AiContentVersion`, `ContentSchedule`, and `PublishingNotification` (hardened with recipient-scoped filtering).

---

## 2. Database Entities & RLS Isolation

All 10 tenant tables include `organization_id` with B-tree FK indexes, composite `(organization_id, created_at DESC)` indexes, and `ENABLE + FORCE ROW LEVEL SECURITY` scoped by `app.current_organization_id`:

- `approval_workflows`, `approval_workflow_versions`, `approval_workflow_stages`
- `content_schedule_revisions`
- `approval_instances`, `approval_delegations`, `approval_tasks`, `approval_decisions`
- `approval_comments`, `approval_audit_logs`

Additive columns link `content_schedules`, `ai_generated_contents`, and `publishing_notifications` without breaking existing records.

---

## 3. Workflow Topology & Stage Rules

- **Precedence Resolution:** Branch + Platform + Content Type -> Business + Platform -> Org Default, respecting `effective_from`/`effective_to` and priority.
- **Stage Types:** `SINGLE`, `SEQUENTIAL`, `PARALLEL` (concurrent tasks & consecutive parallel stage tracks before barrier stages), `CONDITIONAL` (platform, content type, AI-only, keyword, schedule mode predicates), and `OPTIONAL` (non-blocking review).
- **Stage Rules:** `ALL_REVIEWERS`, `ANY_ONE`, `MIN_COUNT`, `SPECIFIC_REVIEWER`, `MANDATORY_FINAL`.
- **Anti-Chaining Delegation:** Bounded window delegations preserve original assignee identity (`original_assigned_user_id`), record `on_behalf_of_user_id` on immutable `ApprovalDecision` rows, and strictly reject chaining (`allow_subdelegation = False`).
