# Prompt 33 audit evidence and reporting

## Verified critical DEV checkpoint

The [December 1, 2026 checkpoint](../../reports/test-reports/platform-audit-20261201T095027451976Z-6125ba30/index.html)
passed the [critical gate](../../reports/test-reports/platform-audit-20261201T095027451976Z-6125ba30/critical-gate.json)
prior to Marketing Automation delivery. After completing the Marketing Automation
implementation and resolving the `AutomationRunMonitor.tsx` polling/invalidation
race and `automation-workflows.spec.ts` synchronization, the full combined DEV
checkpoint (`run_platform_checks.py`, `build_container_images.py`,
`verify_portal_themes.ps1 -Mode themes`, `verify_backend_services.ps1 -VerifyPortals`,
`verify_compose_services.py`, and `platform_audit.py`) is bound to the finalized
clean commit for Prompt 33 closure and merge to `main`. This remains a bounded DEV
checkpoint, not approval for live providers, remote releases, QA or PROD. Later
source changes require fresh verification. Earlier diagnostics and pending
statements below are retained as historical context.


The approved work begins with repository verification and stabilization. Marketing
Automation remains behind the critical-finding gate. This document describes the
repeatable audit and its evidence limits; historical implementation reports are
discovery inputs, not current test results.

## Source baseline

The user's latest-stable policy supersedes historical version examples. The
selected project-local runtimes are Python **3.15.2**, Node.js **26.13.1 LTS** and
uv **0.13.10**. The selected Python and Node versions are recorded in
`.python-version` and `.node-version`; CI reads those files. Official version
references are [Python downloads](https://www.python.org/downloads/windows/)
and [Node.js downloads](https://nodejs.org/en/download/). Existing shared
installations are preserved and are not labelled as the selected latest runtimes.

| Runtime | Project-local executable | Verification scope |
| --- | --- | --- |
| Python 3.15.2 | `.local/venv-latest/Scripts/python.exe` | Version checked; current combined application checkpoint remains pending |
| Node.js 26.13.1 LTS | `.local/tools/node-v26.13.1-win-x64/node.exe` | Version checked; current combined application checkpoint remains pending |
| uv 0.13.10 | `.local/tools/uv-0.13.10/bin/uv.exe` | Separate project tool; shared installations remain untouched |
| pnpm 12.25.1 | `.local/tools/pnpm-12.25.1/native/pnpm.exe` | Official archive checksum and executable version verified; final compatibility checkpoint pending |

The test stack selects Vitest `5.1.2`, jsdom `31.0.1` and the React Vite plugin
`6.3.0`. Mobile dependency remediation is installed; the selected Expo SDK 58
compatibility versions are declared in `apps/mobile/package.json`. Earlier SDK 52
results do not establish compatibility with that stack. Fresh bundle/build checks
belong to the new checkpoint; native APK/IPA and device execution remain unverified.

Recent dependency diagnostics reported **zero known JavaScript advisories across
1,043 resolved dependencies**. The public OSV PyPI advisory archive contained
**27,127 records** and was matched locally against **62 installed Python
packages**, with **zero findings and zero unsupported entries**. The installed
package inventory was never uploaded. These advisory snapshots do not establish
the absence of vulnerabilities or replace application and isolation verification.

## Historical intermediate diagnostic results

These separate runs passed before the final combined source freeze. Their scopes
can overlap; do not add them or promote them into current release evidence.

| Diagnostic scope | Observed passing cases | Current evidence limit |
| --- | ---: | --- |
| Backend excluding real-service E2E | 605 | Intermediate source snapshot; fresh complete checkpoint pending |
| Customer portal components | 63 | Diagnostic scope; not a final portal or platform total |
| Focused cookie-session regressions | 28 | Overlapping shared/admin/customer authentication scope |
| OAuth browser-return regressions | 19 | Mocked provider return and protected-client handoff; no live-provider verification |
| Focused backend OAuth regressions | 6 | Protected POST and legacy state/exchange regressions; not the concurrent real-service run |

At that intermediate snapshot, the combined checkpoint and real-service/browser
checks were pending and Marketing Automation had not started. The verified
critical checkpoint above and subsequent clean combined DEV checkpoint supersede
those earlier statements; Prompt 33 DEV implementation and verification are
ready for finalization and merge to `main`.

## Stabilization checkpoint

- Deployment/rollback ledger requests retain pending status and no longer change
  current environments or claim restored backups without execution evidence.
- Release test evidence is scoped by release and commit; PROD migration backups
  must be VERIFIED. Remote deployment workflows fail before migrations while
  artifact delivery and verified completion remain unimplemented.
- Local operations reject wrong-environment files, missing target configuration,
  live-provider mode, unsupported ports and remote data-store endpoints.
- Process ownership includes executable, creation time and repository identity.
  E2E cleanup is scoped to the invocation and runs after partial startup failures.
  Existing unverified processes are preserved.
- Independent local wrappers, interactive/CI behavior, source audit/report access
  and readiness-checked browser operations reuse the same operational functions.
- Authentication uses new Argon2id hashes with successful-login migration for old
  hashes, strict cookies and required JWT claims. Migration `20261130_0023` changes
  only the deployment-status default; existing release history is preserved.
- Browser OAuth returns now restore cookie identity and consume short-lived
  hash-keyed correlation metadata without persisting credential tokens or codes.
  The client submits JSON to the protected `POST
  /api/v1/integrations/oauth/callback/{provider_id}` route; legacy GET compatibility
  remains. Backend authorization-state reads use `FOR UPDATE` to serialize
  concurrent consumption. Live provider execution is not inferred from focused
  callback tests.
- Billing provider selection now stays mocked throughout DEV/testing/sandbox.
  The existing live adapters synthesize results, so non-sandbox billing is blocked
  with an honest service-unavailable response until real execution is implemented.
- Runtime banners distinguish unavailable metadata from verified sandbox status;
  a disconnected API no longer produces an unsupported claim that mock adapters
  are active. Browser theme cases use explicitly identified metadata fixtures.
- Themes persist across reloads and portal preferences; mobile checks now include
  actual application screens. The mobile build command exports an Android
  JavaScript bundle; the final source-bound export belongs to the new checkpoint.
  It does not establish a native package or device test. The Babel runtime is explicit.
- Both web portals share the Next.js ESLint configuration to address the observed
  build warning. Fresh lint and build output must confirm the updated configuration.

Focused backend, migration/release, reporting-runner and operational regressions
have intermediate execution evidence. Those runs preceded the final combined
source and updated test stack. They do not replace the pending comprehensive
checkpoint; its timestamped manifests will provide the definitive current results.

The legacy host API on port 8000 closed HTTP requests despite accepting TCP.
That observation does not establish the health of the new isolated services.
Their complete current-source backend and browser checkpoint remains pending.
Native APK/IPA and device execution are unverified. Marketing Automation has not
started.

| Capability | Current checkpoint status | Evidence and consequence |
| --- | --- | --- |
| Live billing execution | BLOCKED — provider execution unavailable | `apps/backend/app/modules/billing/gateways/factory.py` returns sandbox adapters in DEV/testing/sandbox and raises `BILLING_PROVIDER_UNAVAILABLE` with HTTP 503 outside those modes. Existing live adapters do not perform verified provider execution. This deliberate fail-closed behavior does not establish working live billing. |
| Remote deployment and restore | BLOCKED — executor unavailable | Release requests remain pending and QA/PROD workflows refuse promotion while remote artifact delivery and verified completion are unimplemented. An approval record cannot substitute for an actual deployment or restore executor. |
| Legacy local API and current isolated journeys | BLOCKED legacy endpoint; new checkpoint pending | The old host endpoint on port 8000 closed HTTP responses. The new isolated helper and build checks are implemented; their final current-source API/database/worker/browser execution remains pending. |
| Native mobile packages | BLOCKED — native toolchain unavailable | APK/IPA build and device execution require platform tooling that is unavailable in this environment. A JavaScript/Android bundle export does not establish a native package build or device test. |
| Marketing Automation | NOT IMPLEMENTED — audit gate remains closed | Implementation has not started because unresolved critical capability and full-stack verification gaps remain. No automation workflow, execution or E2E success is claimed. |

These capability limits are separate from repaired source defects and regression
test outcomes. A passing test that verifies a safe refusal leaves the unavailable
capability blocked. A fixed defect is not reported as a current failure merely
because its historical baseline row remains below. No live E2E completion is
claimed at this checkpoint.

Run isolated portal browser checks after building with `enterprise.ps1 -Action
ui-test`. They start only temporary production portal processes on OS-assigned
ports, use mocked environment/readiness responses, capture screenshots and stop
only processes owned by that invocation. They do not establish full-stack health.
The resulting `results.json` can be imported into the audit alongside current
quality-run manifests. `E2E_REPORT_DIR` keeps browser results separate per run.

Native and CI dependency layout is explicit in `pnpm-workspace.yaml`; dependency
verification fails on inconsistency rather than silently reinstalling packages.

The initial baseline is commit `92dcc70`, with pre-existing uncommitted changes to
the two web portal pages, shared UI shell, loading/environment components and
browser tests. Those changes must be preserved. The repository contains Backend,
Admin Web, Customer Web and one Expo Mobile application. No independent Partner
or Rider application was found during the initial inventory.

The original individual Prompts 1–32 are not stored as available prompt artifacts.
Implementation reports are available for Prompts 29–32; architecture, domain
specifications, migrations, source and tests provide additional traceability.
Individual scope for Prompts 1–10 cannot be reconstructed from the grouped
foundation description. The audit must not invent missing original requirements.

## Repeatable reports

Run from the repository root using the existing virtual environment:

```powershell
.local\venv-latest\Scripts\python.exe scripts/testing/platform_audit.py --environment DEV
```

The tool emits a JSON object containing the actual report directory and overview
path. Each run creates a unique directory under `reports/test-reports/`; previous
runs are retained. The output includes `audit.json`, `index.html` and seven reports:

| HTML file | Evidence scope |
| --- | --- |
| `repository-audit.html` | Detected source findings and explicitly recorded test outcomes |
| `prompt-verification.html` | Thirty-two prompt rows, source/test mappings and verification limits |
| `enterprise-script-validation.html` | Recorded operational test cases |
| `component-ui-ux.html` | Component, screen and hook inventory; static controls and test references; recorded UI cases |
| `environment-comparison.html` | Matching test identities across recorded DEV, QA and PROD results |
| `documentation-synchronization.html` | Missing local Markdown document references |
| `marketing-automation.html` | Recorded automation test cases, or explicit absence of execution evidence |

The HTML includes search, status filtering, sortable columns and expandable test
details. Dynamic text is escaped. The report supports the browser's light or dark
preference and keyboard focus. Report generation does not execute test suites,
start or stop services, read environment secret values or deploy applications.

Prompt classifications are **preliminary pending workflow verification**. Existing
source is labelled Implemented but Not Tested, missing mapped source Not Implemented,
and recorded failures Broken or Failing. None is labelled Fully Implemented and
Verified. The individual original requirements remain unavailable. Files,
component imports, source-level assertions and even a passing individual test
cannot establish that the entire required workflow is implemented correctly.
The JSON records which source artifacts and test sources were found without
converting discovery into functional success.

The machine-readable `capability_blockers` array is separate from unsafe-source
findings and test outcomes. It detects only the current live-billing refusal and
explicit QA/PROD deployment refusal gates from source. Matching billing and
release-governance prompt rows are preliminarily `Partially Implemented` unless
recorded failures require `Broken or Failing`; `classification_final` remains
false. A passing safe-refusal regression can coexist with a blocked capability.
These source-inspected blockers never increase passed, failed or blocked test-case
counts. Local API and native-toolchain observations are documented checkpoint
evidence only and are not hardcoded into the repeatable source detector.

## Binding actual execution evidence

Existing fixed-path JUnit, browser and HTML artifacts are never imported
automatically. Supply an explicit JSON result manifest using `--results`:

```powershell
.local\venv-latest\Scripts\python.exe scripts/testing/platform_audit.py --environment DEV --context
.local\venv-latest\Scripts\python.exe scripts/testing/platform_audit.py --environment DEV --results reports/test-reports/current-run.json
```

Capture the source context immediately before and after executing a suite. A
manifest has this structure; values below describe fields and are not test data:

```json
{
  "provenance": {
    "environment": "DEV",
    "git_commit": "commit returned by --context",
    "workspace_fingerprint": "source digest returned by --context",
    "workspace_fingerprint_before": "source digest before suite execution",
    "workspace_fingerprint_after": "source digest after suite execution",
    "run_id": "unique execution identifier",
    "started_at": "timezone-aware execution start",
    "completed_at": "timezone-aware execution completion",
    "build_id": null,
    "release_id": null,
    "migration_version": null,
    "configuration_fingerprint": null
  },
  "results": [],
  "artifacts": []
}
```

Inline result records require `application`, `module`, `category`, `suite`,
`name`, `status` and a nonnegative finite `duration_seconds`. `details` holds a
concise, redacted diagnostic. Supported statuses are `PASSED`, `FAILED`, `ERROR`,
`SKIPPED`, `BLOCKED`, `NOT TESTED` and `NOT DEPLOYED`. A suite-summary record must
be named as a summary; it must never be presented as individual-case coverage.

Artifact records require `format` (`junit` or `playwright`), `path` relative to
the manifest, `sha256`, `application`, `module`, `category` and `suite`. The tool
checks the recorded artifact digest before parsing individual test cases.
Browser retries marked flaky remain failures for the clean-verification gate.

Commit or final source-fingerprint mismatches reject the manifest. If source
changed during execution, original outcomes are retained as `recorded_status`
and current-verification status becomes `BLOCKED`. This records a moving
workspace honestly. Generated reports and ignored artifacts do not affect the
source fingerprint. Empty or absent evidence produces no passing result or
pass percentage. Missing environment evidence remains `NOT TESTED`; deployment
existence is unknown unless separately established.

## Build provenance and serial checkpoint

Finalize tracked source and documentation before starting the checkpoint. Run
checks serially because available memory is constrained. A passing earlier run,
an existing `.next` directory or a listening TCP port does not verify this source.

The quality runner captures portal compilation inputs immediately before an actual
production build and writes `.local/run/portal-build-context.json` only if those
inputs remain unchanged. Browser verification independently checks its current
full source fingerprint, captured application/shared/configuration and environment
hashes, exact Node/pnpm versions, build IDs and runnable-asset digests. Old evidence
formats, changed compilation inputs or changed assets block verification.
Unrelated documentation, backend or test-fixture edits may reuse unchanged portal
assets; general test results still require their full current source snapshot.
See [ADR-0021](../adr/0021-portal-build-input-provenance.md).

The backend image containing the current OAuth source was rebuilt successfully.
An image build does not establish service or E2E success. On every isolated run,
`verify_backend_services.ps1` strictly compares the immutable image's backend
source digest with the host and refuses a mismatch.

```powershell
.local\venv-latest\Scripts\python.exe scripts/testing/run_platform_checks.py --suite build --python-executable .local\venv-latest\Scripts\python.exe --node-bin-dir .local\tools\node-v26.13.1-win-x64
powershell -NoProfile -NonInteractive -File scripts/testing/verify_backend_services.ps1 -VerifyPortals
powershell -NoProfile -NonInteractive -File scripts/testing/verify_portal_themes.ps1 -Mode themes
```

`-VerifyPortals` combines the real isolated backend E2E suite with four existing
portal journeys and two cookie-session regressions against that new API and
mail inbox. No old container or data volume is reused. Actual collected cases,
outcomes and artifacts come from the new run, not these instructions.


For the existing sample-URL browser journeys, only disposable API and worker
containers receive four explicit globally public DNS fixture entries. The exact
map and scope are included in configuration evidence. The internal network still
blocks external access and production URL safety checks remain active. These
fixtures do not prove live DNS, external hosting or provider execution.

The separate 16-case theme/callback browser suite runs actual portal bundles
with explicit API metadata/readiness fixtures. It checks responsive themes,
persistence, keyboard behavior and safe OAuth-return recovery; its fixture
results do not establish real API, database, worker or provider execution.
Import each suite's own provenance-bound manifest rather than merging fixed-path
historical artifacts. Both browser modes require current build evidence.

## Restricted-role integration finding

A fresh isolated run applied all 23 migrations and passed restricted-role API and
worker readiness. It then exposed tenant-context failures while creating the
initial organization audit record during registration. This is a critical
availability finding (P33-RLS-002); the privileged-runtime risk is addressed by
ADR-0015, and its registration transaction correction is recorded in ADR-0018.

The correction binds only trusted new or verified organization identifiers and
keeps user, organization and initial audit creation atomic. It does not relax RLS
or elevate the application role. A new current-source real-service run is required
before this finding can be marked resolved. Process startup metadata races and
portal readiness addresses also require actual local execution after correction.

The subsequent run passed registration and both new RLS regressions, then exposed
transaction-local context loss after checkout commits (P33-RLS-003) and global
invoice-number collisions from tenant-scoped row counting (P33-BILL-002).
ADR-0019 preserves authorized session scope across transactions while clearing it
on teardown; ADR-0020 generates full UUID-based new invoice references. Existing
invoices, tenant policies and database privileges remain unchanged. Current-source
workflow evidence is still required for these corrections.

The next run passed 17 of 25 real-service cases, including registration, concurrent
invoice persistence and core worker paths. Its eight remaining failures shared one
cause: verified webhook ingestion refreshed its event after losing local context.
The shared ingestion service now binds the database routing UUID only after
signature, replay-window and route checks (P33-RLS-004, ADR-0019). Verification is
pending a new run; temporary signing-secret lookup remains transaction-local.

The following isolated run passed all 25 real-service cases without failures or
skips, including concurrent invoices, tenant transaction boundaries, verified
webhooks and worker execution. The latest package-manager selection is private
pnpm 12.25.1, verified against the official release and archive checksum; the
existing global installation is preserved. Final quality/build and browser checks
run after the tooling/source freeze. Package-manager selection uses the canonical
packageManager pin, validates its actual executable version and records it in
build evidence. Native health probes use IPv4 listeners while browser URLs retain
localhost for cookie behavior.

## Initial findings requiring verification

These findings were observed before the approved stabilization work. They are
baseline findings, not a statement that subsequent fixes remain absent.

| ID | Priority | Baseline observation | Required verification |
| --- | --- | --- | --- |
| P33-OPS-001 | Critical | Default local deployment selected a production path; explicit environment lookup could fall back to the default file | Fail-closed target/configuration tests and approval enforcement |
| P33-OPS-002 | High | Saved process numbers were trusted without ownership verification; E2E cleanup could stop existing services | Stale process and test-owned cleanup regression checks |
| P33-OPS-003 | High | Required independent local-control scripts and interactive operational menu were absent | Script interoperability, syntax and supported-operation execution |
| P33-CI-001 | High | QA/PROD workflows built on runners without established artifact delivery and could succeed when remote URLs were missing | Fail-closed remote validation; approved exact-artifact deployment evidence |
| P33-TEST-001 | High | Existing report inputs had no shared run/environment/source provenance | Manifest rejection, history retention and environment-comparison tests |
| P33-MOB-001 | High | Mobile type checking excluded application screens; the build script only printed guidance | Real screen type checking and accurately recorded build availability |
| P33-UI-001 | Medium | Theme selection did not persist or initialize from a saved/system preference | Theme persistence and route/refresh/browser checks |
| P33-DOC-001 | High | Required `docs/product/PRD.md` was missing and status sections contradicted the actual mobile inventory | Restore an accurate requirements baseline and validate document references |
| P33-AUTH-001 | Medium | Password hashing used PBKDF2 while the charter specifies Argon2id | Compatible hash migration and regression tests; preserve existing accounts |
| P33-AUTH-002 | Medium | Session cookies used SameSite=Lax rather than the charter's Strict policy | Authentication, OAuth and browser-flow assessment before changing policy |

The static detector checks selected concrete signatures and missing documents. A
signature disappearing is evidence of a source change, not proof of a successful
fix. Operational, database, browser, provider, mobile-device and environment
verification must be recorded separately. All integration automation must use
mock adapters or the local capture inbox and must not perform real external
marketing actions.

## Reporting regression checks

```powershell
pnpm exec cspell lint scripts/testing/platform_audit.py scripts/testing/tests/test_platform_audit.py docs/project-management/PROMPT_33_AUDIT.md --no-progress
.local\venv-latest\Scripts\python.exe -m ruff check scripts/testing/platform_audit.py scripts/testing/tests/test_platform_audit.py
.local\venv-latest\Scripts\python.exe -m ruff format --check scripts/testing/platform_audit.py scripts/testing/tests/test_platform_audit.py
.local\venv-latest\Scripts\python.exe -m unittest discover -s scripts/testing/tests -v
```

These checks validate the audit/reporting utility only. They do not replace the
platform's backend, frontend, mobile, operational, integration or browser suites.

## Controlled local quality runner

`scripts/testing/run_platform_checks.py` coordinates the existing installed tools
and package scripts. It supports this fixed allowlist: `spell`, `ruff`, `format`,
`backend`, `lint`, `type-check`, `shared-ui`, `admin`, `customer`, `mobile`,
`operations`, `reporting`, `unit` and `build`. The default uses separate application suites;
`unit` retains the aggregate command as an explicit alternative. Spell checking runs first even
when only a later suite is selected. A failed, unavailable or source-changing
spell-check run blocks dependent checks. Other failures are recorded while the
remaining selected checks continue. A nonzero final exit indicates failed or
blocked checks.

```powershell
.local\venv-latest\Scripts\python.exe scripts/testing/run_platform_checks.py --list
.local\venv-latest\Scripts\python.exe scripts/testing/run_platform_checks.py --suite backend --suite unit
```

With no selectors the runner executes the default local checks. It never
installs packages, starts applications, runs migrations, calls deployment tools
or selects E2E suites. The backend command excludes the real-service E2E folder
and writes a fresh JUnit artifact. The runner records installed Python and Node
versions, sanitized logs, exit codes, durations and a separate provenance-bound
manifest per check. Before/after source fingerprints identify changes made while
a suite was running. Missing executables produce `BLOCKED`, not success.

Command outcomes and individual test cases are counted separately. In
particular, `pnpm test` or `pnpm build` returning zero establishes that command's
outcome; it does not manufacture per-application, per-feature or native-device
test records. Explicit JUnit artifacts supply backend, per-application and
operational cases. Workspace lint, typing and build commands bypass old task
cache results at the comprehensive verification checkpoint.
Original test outcome and current-source verification remain distinct when the
workspace changes during execution.

The runner uses the invoking Python and automatically selects the installed
private Node runtime. Both versions are checked against the project pins before
checks run; a mismatch fails explicitly.

The active runtime policy is the user's latest-stable Python and Node requirement,
which supersedes older pinned-version language in the charter. The runner records
actual versions and does not label an installed version as latest without an
independent version check. `--python-executable` selects an already installed
project Python runtime for all Python checks; `--node-bin-dir` prepends a project
Node directory to the child-process PATH. Neither option changes global runtimes
or installs dependencies. Child processes drop conflicting color overrides and
disable the optional pytest cache provider to avoid unnecessary Windows cache
writes; timestamped JUnit evidence and logs remain enabled.


## Restricted database roles and isolated service verification

The audit also found that Compose reused its bootstrap PostgreSQL identity for
application connections. Superuser and BYPASSRLS roles defeat tenant policies.
[ADR-0015](../adr/0015-application-database-role-isolation.md) records the runtime
refusal guard, separate migration connection, and restricted-role initialization.
Existing databases are preserved and need safe application-role provisioning
before a restart with the new guard. No old role is silently altered.

The JavaScript advisory scan after dependency remediation reported zero known
advisories across 1,043 resolved dependencies. The public OSV PyPI archive was
downloaded and matched locally: 27,127 advisory records, 62 installed packages,
zero findings and zero unsupported entries. No installed inventory was uploaded.
These diagnostics do not establish application security or final workflow health.

`verify_backend_services.ps1` creates invocation-owned, isolated DEV test services
using already installed local images and a new restricted application role. It
never attaches existing data volumes or reuses application containers. It runs
migrations and explicit DEV seed data before the existing backend E2E suite,
checks real readiness, sanitizes artifacts, records source provenance, and
verifies ownership labels during cleanup. Missing prerequisites and failures stay
visible; the script does not pull images, deploy remotely, or contact live providers.

```powershell
powershell -NoProfile -NonInteractive -File scripts/testing/verify_backend_services.ps1 -VerifyPortals
powershell -NoProfile -NonInteractive -File scripts/testing/verify_portal_themes.ps1
```

Use `-VerifyPortals` to include real cookie workflows while the invocation-owned
backend and mail services remain available. This remains separate from the
default `themes` browser mode and its 13 fixture-based theme/callback cases.
Both modes require the source-bound build marker described above. Native
devices, live provider OAuth/publishing, live billing and remote QA/PROD execution
remain outside those browser claims.


Package-manager validation uses the exact `packageManager` version outside the
repository before running commands. pnpm 12 sets `pmOnFail: ignore` to disable
automatic manager resolution; the project's explicit version gate remains strict.
The private executable and selected Node runtime are added only to child/process
paths, preserving shared global installations.

## Compose and PowerShell verification

The local checkpoint includes infrastructure validation in addition to lint,
type checks, unit/component tests and application builds. The validator anchors
paths to the repository, parses every Git-visible PowerShell script, checks
explicit base/DEV/QA/PROD template configurations, and fails if required tools or
inputs are missing or change. Configuration checks do not start QA or PROD.

Local wrappers preserve command failures. Git hooks inspect staged content and
use installed project tools without downloading packages; pre-release success
means the local checkpoint passed, not that remote release approval was granted.

Build current local container images with
`python scripts/testing/build_container_images.py`, then run
`python scripts/testing/verify_compose_services.py` with the selected private
Python. Images are bound to captured source inputs and immutable IDs. Compose
runtime verification uses fresh, labelled resources, an internal network and no
published ports. It preserves the original service commands except a one-process
test worker, and verifies migrations, restricted roles, API/Redis/SMTP and portal
assets before ownership-checked cleanup. It never adopts existing data volumes.
The isolation overlay follows [Docker merge rules](https://docs.docker.com/reference/compose-file/merge/).

The local mail image is pinned to Mailpit v1.34.0, the stable release verified
from the [official releases](https://github.com/axllent/mailpit/releases/tag/v1.34.0).
Mailpit is used only for local captured test mail. Existing encryption material
is preserved; changing keys silently would prevent decryption of existing data.

The latest timestamped manifests record the actual results and checked scope.
Passing configuration or service smoke checks do not establish full provider,
mobile device, QA or PROD readiness. Marketing Automation remains gated.

New Compose database volumes initialize with password authentication for TCP and
local sockets. Existing volumes and their authentication rules are preserved.
Published DEV ports default to the loopback address; `HOST_BIND_ADDRESS` requires
an explicit override for access from another computer. Mail capture uses a host
allowlist and disables automatic external version checks. The disposable runner
stops consumers before their database and broker dependencies.

The temporary S3-compatible store has a single local volume. Its startup notice
about host failure is an acknowledged DEV topology limitation, not evidence of
storage redundancy or production availability. Logs remain visible for review.

PostgreSQL stays on the existing major-version data format until a preserving
upgrade is prepared and verified. Newer official images changed their data
directory layout; replacing a major image over an existing volume is not a safe
upgrade. See the [official PostgreSQL image upgrade guidance](https://github.com/docker-library/docs/blob/master/postgres/README.md).
This compatibility hold is recorded explicitly and is not labelled latest stable.

### Reusing unchanged portal builds

After an actual verified portal build, `run_platform_checks.py
--reuse-portal-builds` can verify the original captured portal inputs, tools, build
identifiers and runnable assets before and after a fresh mobile export. Missing
or changed portal evidence blocks this option. The original portal build context
is retained; it is never rewritten to make an old build appear new. All other
selected checks still run against the complete current source snapshot.

The default pre-release hook continues to request the full actual build. This
explicit option saves repeated portal compilation after unrelated operational
script or documentation changes while still rebuilding the mobile JavaScript
export and checking source stability.

## Server access log finding

A direct trace of the installed Uvicorn access logger confirmed that the legacy
GET OAuth callback could put authorization query values into original server
stdout. The path-only application middleware and exported-report redactor did
not cover that separate logger. The correction omits queries at emission while
preserving request semantics and useful access metadata; see
[ADR-0022](../adr/0022-private-http-access-logging.md). External proxy logs remain
unverified until an actual deployment target is selected and checked.

## Current tooling and deferred payment configuration

The current source selects Next.js **16.4.6**, React **19.3.1**, ESLint
**10.16.0** and native TypeScript CLI **7.0.2**. Framework and lint integrations
use compatibility package `@typescript/typescript6` **6.0.2**, which exports
classic compiler API **6.0.3**. These are different execution paths; a native CLI
check does not prove which compiler API a framework invoked. The previous
JavaScript advisory count above predates the updated lockfile and must not be
used as its current result. See [ADR-0024](../adr/0024-latest-web-compiler-tooling.md).

Per the user, payment-provider approvals and API details will be supplied later.
DEV, QA and PROD example files now expose blank, separate provider fields; no
actual environment file or credential was changed. Missing keys are valid while
billing remains inactive. Selecting Stripe or Razorpay does not enable a live
adapter. Non-sandbox payment operations continue to fail closed until real
provider execution is implemented and tested. See
[ADR-0023](../adr/0023-payment-configuration-readiness.md).

The updated lockfile advisory check reported **zero known advisories across
894 resolved dependencies**. All five workspace Native TypeScript 7.0.2 checks
passed; both Next.js type-generation commands and subsequent portal checks
passed. Next.js selects the compatibility package classic checker for its own
build validation. These focused checks precede the final combined checkpoint.

## Additional prerequisite findings before final validation

Independent review found an unvalidated inherited migration target, ambiguous
selected-file fallback, sandbox SMTP egress and duplicate campaign lifecycle
transitions under overlapping schedulers. The prior checkpoint was deliberately
stopped; its partial results are diagnostic only. ADRs 0025–0027 document the
corrections and their evidence requirements. Local files now require explicit
routing/mail fields; private files are preserved. Native service readiness uses
protocols and exact owned worker/scheduler identity. The public E2E command uses
the isolated verifier rather than the configured user's database.

The shared confirmation dialog now manages initial focus, trapping, return,
stacked dialogs and unique descriptions. Authorization reserves its popup during
the user gesture and handles blocked, closed or failed windows honestly; aborted
initiation removes only its own pending correlation. These changes require fresh
component and actual browser checks. The theme suite now includes three
authenticated UI fixtures for delayed authorization, blocked popups and dialog
keyboard behavior, making 16 planned fixture cases. Counts come from actual run
artifacts, including the new scheduler and campaign real-service regressions.

The native mail smoke exposed an auxiliary-listener startup race. Readiness now
waits within a bounded budget for SMTP before checking the inbox. The selected
private uv version is checked before dependency changes. Intermediate native
execution verified setup, status, health, message capture, restart, logs and stop;
both PowerShell engines passed 89 focused cases. These diagnostic runs precede
the final source freeze and do not establish every menu branch or remote action.

Actual browser review also exposed missing label associations in both sign-in
forms and shared transitions that ignored reduced motion. Authentication labels
now bind unique field IDs, password managers receive appropriate completion
hints, and the shared theme respects reduced motion across surfaces. Browser
checks cover named sign-in, registration and reset fields. Fresh final builds,
screenshots, real-service journeys and quality manifests remain required before
opening the bounded DEV Marketing Automation gate. Existing legacy palette and
navigation patterns remain a documented design-system migration item; the audit
does not certify every inherited screen as production-ready.

The actual report menu lookup encountered an unreadable legacy cache while
recursing through unrelated test artifacts. It now selects complete, direct
indexes only from generated platform-audit directories and rejects link entries.
Focused regressions cover newer nested reports and incomplete audit directories;
the public audit/report commands must pass against the real report tree as well.

Authenticated mobile screenshot review found overlapping header groups and a
compressed product mark. The existing shared shell now places context above
actions on smaller screens, keeps the mark legible and gives the organization
selector the available width. Fixture and real-session browser cases check the
actual element bounds. Navigation and screenshot helpers wait for verified
environment metadata and pending API requests before replacing a document;
network failures remain recorded, including a sanitized failure category.
The local browser-to-container bridge also closes its upstream HTTP connection
after each operation to avoid reusing an idle connection through the TCP relay.
No request retry or error suppression is added. Transport diagnostics expose
only fixed categories; regression checks ensure raw exception text, which may
contain credentials, cannot enter the evidence log.

Parameterized test labels include a non-secret case ordinal so their JUnit
identities remain distinct. The report assembler still rejects ambiguous
duplicate identities rather than silently merging or dropping them. Independent
PowerShell 5.1 and 7 executions retain separate raw JUnit evidence; the combined
environment comparison imports one case set and links the other engine's
command and original evidence explicitly.
