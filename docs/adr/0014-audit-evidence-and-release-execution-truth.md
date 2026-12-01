# ADR-0014: Audit evidence and release execution truth

Date: November 30, 2026

Status: Accepted for DEV stabilization under the approved Prompt 33 plan.

## Context

The repository records approvals and release requests but has no implemented remote
artifact delivery and verified completion integration. The previous service could
mark a request successful and change the environment's current release without
executing a deployment. Rollback likewise marked a backup restored without running
a restore. Historical fixed-path reports did not bind results to a source snapshot.

Authentication also differed from the charter: new passwords used PBKDF2 and
cookies used SameSite=Lax. The existing cryptography dependency supports Argon2id
PHC strings starting with version 45.0.0, as documented by the
[maintainer](https://cryptography.io/en/45.0.4/hazmat/primitives/key-derivation-functions/).

## Decision

- The active user runtime policy supersedes historical architecture pins. Local
  validation and CI select Python 3.15.2 and Node 26.13.1 from the project version
  files. Container definitions use those exact releases and uv 0.13.10; a changed
  definition is not evidence of a successful container build. Existing mobile
  framework compatibility remains a separate verification requirement. Mobile uses
  the published Expo 58.1.0 stable compatibility map, with React 19.3.1 satisfying
  React Native's declared peer range. This replaces the old router's undeclared
  imports and vulnerable tooling rather than overriding incompatible major APIs.
  PostCSS stays within its compatible major at 8.5.34 or later. The fingerprint
  tool alone selects minimatch 11 after checking its public API usage; other
  minimatch consumers keep their declared versions. Fresh audit and build evidence
  is required for this dependency remediation.

- Billing adapters currently synthesize provider identifiers and successful
  results. Application billing always uses mocks in DEV/testing/sandbox, and
  non-sandbox operations fail with `503 BILLING_PROVIDER_UNAVAILABLE` until real
  provider execution is implemented. Explicitly selecting a mock provider cannot
  turn a production payment request into a simulated successful payment.

- Deployment and rollback requests remain QUEUED, or DISPATCHED after a successful
  workflow dispatch. They do not change environment, promotion, release or backup
  completion records. No success transition is exposed until an authenticated
  executor and independently checked completion evidence are implemented.
- Remote DEV, QA and PROD workflows fail before migrations while remote artifact
  delivery and verification remain absent. Local DEV remains supported. Workflow
  presence, approval records and dispatch acceptance do not prove deployment.
- Promotion evidence must match both release ID and commit, including when callers
  explicitly select test run IDs. A zero-test or failed run cannot satisfy the gate.
  Production schema deployment requires a VERIFIED backup, rather than a CREATED row.
- New password hashes use Argon2id through the existing cryptography dependency
  with a minimum version of 45.0.0. Existing PBKDF2 hashes remain readable and are
  upgraded only after a successful active-account login. No schema change or mass
  password reset is required. Async identity flows offload password computation.
- Authentication cookies use SameSite=Strict, HttpOnly, and Secure on QA, staging
  and production. Local HTTP development retains non-Secure cookies.
- Audit reports import only explicitly supplied results with matching environment,
  commit and workspace fingerprint. Historical results and changing workspaces do
  not count as verification of current source. Missing results remain NOT TESTED.

## Alternatives and consequences

Keeping optimistic completion records would preserve misleading behavior and is
rejected. Adding a deployment provider without known infrastructure and credential
contracts would invent operational capabilities and is rejected. Completion
integration, exact artifact promotion, real QA testing and restore verification
remain tracked blockers. Existing requests and history are preserved.

Migration `20261130_0023` changes only the deployment status default to QUEUED and
provides a reversible downgrade; it never rewrites existing history. Existing enum
values and response fields are reused. API consumers must treat QUEUED and DISPATCHED as pending work. This ADR
does not authorize any QA or PROD deployment.
