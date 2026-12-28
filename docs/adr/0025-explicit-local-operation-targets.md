# ADR-0025: Bind local operations to explicit, verified DEV targets

Date: December 1, 2026

Status: Accepted for approved stabilization; current-source runtime verification remains required.

## Context

Local migration execution preferred MIGRATION_DATABASE_URL, but native validation
checked only the ordinary application URLs. Inherited settings and Pydantic's cwd
.env fallback could therefore select an unvalidated target. On Windows PowerShell
5.1, setting an environment variable to an empty string removes it; an explicit
blank alone cannot suppress a different dotenv file.

## Decision

Require explicit local routing and mail settings in the selected DEV file, with
blank optional migration and public-storage overrides allowed. Validate database,
Redis and S3 schemes, loopback authorities and supported native ports before
import. Reject query/fragment routing overrides and ambiguous inherited values.
Require capture-only or disabled mail with loopback capture settings. Never print
endpoint values or credentials in guard errors.

After validation, set SOCIONAI_ENV_FILE to the exact resolved selected file. Backend
get_settings reads this file exclusively when selected and fails closed if it is
missing; otherwise the existing default dotenv behavior is preserved. This binds
blank and populated fields to the selected file. Existing private
files are preserved; older DEV files need explicit missing keys, including
S3_PUBLIC_ENDPOINT_URL= when no override is intended.

The public E2E action delegates to verify_backend_services.ps1 -VerifyPortals,
which owns fresh isolated resources, rather than migrating the user's configured
database. Native health requires SQL, authenticated Redis, signed read-only S3,
owned destination-specific worker ping and an owned process's scheduler lease.
Listening ports and PID files alone cannot establish readiness. Startup refuses
to adopt an occupied infrastructure port that fails its protocol check.

## Verification and limits

Run the focused operations regressions under Windows PowerShell 5.1 and PowerShell
7, then the actual canonical hook, Compose stack and disposable backend/browser
flows. Protocol fixtures verify guard/error handling; they do not prove a native
service installation or every menu operation. No QA/PROD action is authorized.
