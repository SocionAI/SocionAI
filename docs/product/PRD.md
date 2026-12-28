# SocionAI product requirements registry

Updated: December 1, 2026. Scope: approved Prompt 33 audit, stabilization and automation.

SocionAI requirements are detailed in [Product Vision](PRODUCT_VISION.md),
[Business Model](BUSINESS_MODEL.md), [Module Catalog](MODULE_CATALOG.md) and
[User Journeys](USER_JOURNEYS.md). Internal package/API identifiers remain compatible.

The original Prompt 1–32 request texts are unavailable in this checkout. Existing
implementation reports are historical claims, not proof that workflows currently
pass. See the [audit and verification guide](../project-management/PROMPT_33_AUDIT.md).
This registry does not reconstruct missing original acceptance criteria.

| ID | Approved requirement | Required evidence |
| --- | --- | --- |
| AUD-001 | Audit Prompts 1–32 and resolve critical defects before automation | Source-backed matrix, regression and real-service results |
| OPS-001 | One native Windows control centre with independently executable local scripts | Ownership-safe lifecycle, readiness and CLI/menu tests |
| OPS-002 | Separate environments with approved releases and verified backups | Negative gate tests and actual deployment evidence |
| TEST-001 | Test backend, portals, mobile, shared components and operations | Actual exit codes, durations and machine-readable results |
| TEST-002 | Generate HTML and environment comparison reports | Commit, workspace, environment and run provenance; explicit unknowns |
| UX-001 | Share SocionAI branding, tokens, navigation and components | Browser, responsive and accessibility checks |
| UX-002 | Persist Light, Dark and System themes without startup flash | Component and browser route/reload tests |
| SEC-001 | Protect sessions, credentials, tenant boundaries and provider actions | Authentication, isolation, encryption and sandbox tests |
| AUTO-001 | Start automation only after critical audit findings are resolved | Recorded verification gate |
| AUTO-002 | Use supported triggers/actions with bounded, idempotent execution | Capability, quota, retry, loop and failure-recovery tests |
| AUTO-003–012 | Workflow builder, durable execution and monitoring | [Implementation and acceptance plan](MARKETING_AUTOMATION.md) |
| TOOL-001 | Use latest stable software verified from maintainers | Actual version and compatibility results; previews excluded |

Actual applications are Admin Web, Customer Web and one Expo Mobile app. Agency
capabilities live within Customer Web. Separate Partner and Rider apps are not
assumed. JavaScript export success does not prove an APK or IPA build.

QA and PROD require separate explicit approval. Tests must not publish real posts,
send external bulk messages, charge cards or spend advertising money. Prompt 34
remains outside the authorized scope.
