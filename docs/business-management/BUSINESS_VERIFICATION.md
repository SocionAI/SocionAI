# Internal Business Verification Lifecycle

> **Document ID:** `BIZ-VER-2026-003`  
> **Module Location:** `apps/backend/app/modules/business/`  
> **Status:** Active & Implemented (Prompt 16 / Milestone 6)

---

## 1. Internal vs. Third-Party Platform Verification

**Critical Governance Rule:** SocionAI internal business verification validates tenant-submitted business identity and administrative documentation inside the SocionAI platform. A `VERIFIED` internal status **never** implies or claims official verification on external platforms (such as Google Business Profile, Meta Business Manager, LinkedIn, or WhatsApp Business), which maintain separate external OAuth and verification lifecycles.

---

## 2. Supported Verification States

`VerificationStatus` defines the full internal workflow state machine:

| Status | Meaning |
| :--- | :--- |
| `NOT_SUBMITTED` | Initial default state when a business profile is created |
| `PENDING` | Business team has submitted documents/notes awaiting review |
| `UNDER_REVIEW` | Administrator has opened the request for inspection |
| `VERIFIED` | Internal SocionAI business profile verification approved |
| `REJECTED` | Verification declined with `review_notes`; eligible for resubmission |
| `SUSPENDED` | Previously verified profile suspended pending compliance review |

---

## 3. Audit Trail & History

Every verification submission (`POST /api/v1/businesses/{id}/verification`) and administrative review decision (`POST /api/v1/businesses/{id}/verification/review`) writes:
1. A persistent request record in `business_verification_requests` (`submitted_by_id`, `reviewed_by_id`, `documents`, `submission_notes`, `review_notes`, `reviewed_at`).
2. An immutable transition entry in `business_verification_history` (`from_status`, `to_status`, `changed_by_id`, `change_reason`, `created_at`).
3. A tenant audit record in `business_audit_logs`.
