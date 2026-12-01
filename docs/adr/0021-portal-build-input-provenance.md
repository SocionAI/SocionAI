# ADR-0021: Bind portal build evidence to captured compilation inputs

Date: December 1, 2026

Status: Accepted for approved audit stabilization.

## Context

A repository-wide source fingerprint correctly identifies each validation run,
but documentation, backend and test-fixture edits do not change compiled portal
assets. Rebuilding both portals for those unrelated edits consumes local memory
and does not add coverage. Reusing a build without knowing its original inputs
would weaken evidence.

## Decision

Capture a separate, deterministic compilation-input manifest immediately before
an actual production build. Include both application trees, shared packages,
dependency and compiler configuration, ignored local environment files as hashes,
and the consumed build environment as hashes. Refuse to write evidence if those
inputs change during compilation. Preserve the original full source context,
exact runtime versions, build identifiers and runnable-asset digests.

Browser verification independently validates its current full source fingerprint
and compares current compilation inputs with the captured manifest. Unrelated
source changes may reuse unchanged portal assets; application, shared-package,
lockfile, configuration or environment changes require a fresh build. Expected
build environment and runtime service endpoints are recorded separately. Never
reconstruct missing input evidence from an older bundle or relabel its origin.
Old evidence formats are rejected.

General test manifests remain bound to their complete source snapshots. This
decision does not turn historical test results into current evidence or authorize
release promotion.

## Verification

Regression checks cover allowed unrelated source changes, rejected compilation
input and environment changes, caller fingerprint mismatch, old evidence formats,
changed tools, and changed build assets. Fresh actual builds and browser execution
remain required for the final validation checkpoint.

The explicit portal reuse option checks the original portal proof before and
after a fresh mobile export, rejects proof replacement, and preserves its build
origin. It does not reuse mobile output or weaken complete-source checks for
other validation suites. Default pre-release behavior still runs actual builds.

Portal type checking imports the shared browser-session contract from
`tests/unit`. Both native and container input records include this directory,
and both portal Docker builder stages copy it from the original context after
workspace pruning. The production runner still receives only standalone output.
Keep type checking enabled; a pruned context must include every compiler input.

Next.js 16 creates `server/route-cache` files after startup. Schema 3 records
an explicit immutable-output policy and individual file hashes, excluding only
that exact generated cache directory. Root runtime manifests, compiled server
code and static assets remain verified. Cache contents are runtime state, not
build identity; actual browser checks still validate the served responses. Old
schemas and different exclusion policies require a fresh build. Verification
never rewrites an existing proof to accept changed files.
