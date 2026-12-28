# 07 — Performance & Scalability Audit

## Observations
- **OpenAPI Schema Size:** `/openapi.json` returned HTTP `200` with `2,012,130` bytes (~2 MB) and exceeded a 10s cold timeout on first probe before succeeding within 20s. Consider splitting or caching schema generation if external clients poll `/openapi.json`.
- **Vitest jsdom Overhead:** `apps/customer-portal` Vitest suite (30 files, 125 tests) spent 67% of its 172s duration creating 30 separate `jsdom` environments. Switching Vitest config to `pool: "vmThreads"` (per Vitest's own recommendation) would cut unit test wall-clock time significantly.
- **API Rate Limiting:** `automation-workflows.spec.ts:257` hit HTTP `429` on `POST /api/v1/businesses` after consecutive E2E runs in the same minute window, confirming Redis token-bucket rate limiting is active.
- **Turbo / pnpm Path:** On Windows hosts where `pnpm` is managed via `corepack`, `turbo run` fails with `Unable to find package manager binary`; invoking `corepack pnpm -r --if-present run <script>` runs all 13 packages cleanly.
