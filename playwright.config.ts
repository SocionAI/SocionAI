import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const reportDirectory = process.env.E2E_REPORT_DIR ?? "reports";

/**
 * Playwright E2E test configuration.
 * Tests target Customer Portal (port 3000), Partner Portal (port 3001), and Admin Portal (port 3002).
 *
 * Usage:
 *   .\enterprise.ps1 -Action e2e    # Full automated run (Backend + Frontend + HTML Report)
 *   pnpm test:e2e                   # Run all Playwright specs directly
 *   pnpm test:e2e:report            # Build combined HTML evidence report
 *   pnpm exec playwright show-report reports/playwright-html
 *
 * Prerequisites (if running pnpm test:e2e directly without enterprise.ps1):
 *   1. Start Docker infrastructure: docker compose up -d db redis minio
 *   2. Run migrations & admin seed: .\enterprise.ps1 -Action migrate
 *   3. Start backend + worker: uvicorn app.main:app --port 8000 / celery worker
 *   4. Start portals: pnpm --filter admin-portal dev / pnpm --filter customer-portal dev / pnpm --filter partner-portal dev
 */
export default defineConfig({
  testDir: "./tests/e2e/playwright",
  outputDir: path.join(reportDirectory, "playwright-artifacts"),
  timeout: 60_000,
  retries: 1,
  workers: 1, // sequential to keep deterministic shared DB state
  fullyParallel: false,

  reporter: [
    ["list"],
    ["html", { outputFolder: path.join(reportDirectory, "playwright-html"), open: "never" }],
    ["json", { outputFile: path.join(reportDirectory, "playwright-results.json") }],
  ],

  use: {
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    baseURL: "http://localhost:3000",
  },

  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
