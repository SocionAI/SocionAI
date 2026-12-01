# ADR-0024: Select stable web and compiler tooling with an explicit compatibility API

Date: December 1, 2026

Status: Accepted for approved audit stabilization; final combined verification remains required.

## Context

The active user directive requires current stable releases rather than historical
framework examples. Next.js 15.5.29 was an installed backport, not the latest
stable major. The stable native TypeScript compiler also has a different delivery
model from packages that consume the JavaScript compiler API. Treating these as
one version would conceal which compiler or API a check actually exercised.

## Decision

Select Python 3.15.2, Node.js 26.13.1 LTS, uv 0.13.10 and pnpm 12.25.1. Preserve
the repository version files and root package-manager pin as the selection
sources; retain private project installations without replacing shared global
runtimes.

Both web portals select Next.js 16.4.6 with React and React DOM 19.3.1. ESLint
10.16.0 uses the shared `@next/eslint-plugin-next` 16.4.6 configuration through
`nextPlugin.configs["core-web-vitals"]`. Preserve the shared library rules,
including explicit-any rejection and unused-variable checking. Remove the unused
`eslint-config-next` dependency rather than install its unused legacy plugin
stack or weaken peer requirements to retain it. Do not add preview packages or
peer-version overrides to force this migration.

Install native TypeScript 7.0.2 through the neutral package alias
`typescript-native: npm:typescript@7.0.2`. This project-specific alias avoids
colliding with optional preview-compiler peer detection. Keep
`typescript: npm:@typescript/typescript6@6.0.2` for consumers that need the
JavaScript compiler API. The compatibility **package version is 6.0.2**, while
its exported **compiler API reports 6.0.3**. Neither number is the native compiler
version. Workspace type checks use native CLI 7.0.2. A resolved-checker probe
confirmed that Next.js 16 selects the compatibility package's `bin/tsc6` for its
built-in build check. Record that selected checker and exported API separately;
do not describe the framework check as native TypeScript 7 verification.

Keep Next.js's normal bundler selection and existing standalone deployment
settings. Validate shared-package resolution, Tailwind, generated types and
standalone assets against the selected framework. Do not introduce a blanket
Webpack fallback, skip type checking, or weaken lint rules to obtain a green
build. Generated configuration changes require review before the source freeze.

PostgreSQL remains on major version 16 and its established pgvector data layout.
This is an explicit compatibility hold, **not a latest-major claim**. A database
major upgrade requires a preserving plan, verified backup and restore, migration
and tenant-isolation checks against the new layout. Replacing an image over an
existing data volume is not an upgrade procedure.

## Verification

Keep runtime and package-version probes distinct from lint, type checking,
component tests, production builds, browser workflows and disposable Compose
execution. Existing pre-migration passes remain historical evidence. Framework,
lockfile or compiler-input changes invalidate the affected build proofs and
require fresh builds before browser or container verification can count.

The combined checkpoint must preserve complete source provenance, actual tool
versions and the native-versus-compatibility distinction. User-supplied deployment
credentials are not required for this source migration and must stay outside
tracked files. QA and PROD execution still require their separate approvals.

## Official references

- [Next.js 16 upgrade guide](https://nextjs.org/docs/app/guides/upgrading/version-16)
- [Next.js ESLint configuration](https://nextjs.org/docs/app/api-reference/config/eslint)
- [Next.js TypeScript 7 support](https://nextjs.org/docs/app/api-reference/config/typescript#using-typescript-7)
- [Official TypeScript 7 side-by-side migration](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/)
- [TypeScript stable native package](https://www.npmjs.com/package/typescript)
- [TypeScript compatibility API package](https://www.npmjs.com/package/@typescript/typescript6)
- [Official PostgreSQL image upgrade guidance](https://github.com/docker-library/docs/blob/master/postgres/README.md)
