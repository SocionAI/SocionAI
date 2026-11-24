import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright E2E test configuration.
 * Tests target both Admin Portal (port 3000) and Customer Portal (port 3001).
 *
 * Usage:
 *   pnpm test:e2e                   # Run all Playwright specs
 *   pnpm test:e2e:report            # Run + generate HTML report
 *   pnpm exec playwright show-report reports/playwright-html
 *
 * Prerequisites:
 *   1. Start Docker infrastructure: docker compose -f infrastructure/docker/docker-compose.yml up -d
 *   2. Start backend: uv run uvicorn apps.backend.app.main:app --reload --port 8000
 *   3. Start Admin Portal: pnpm --filter web-admin dev
 *   4. Start Customer Portal: pnpm --filter web-customer dev
 */
export default defineConfig({
  testDir: "./tests/e2e/playwright",
  timeout: 60_000,
  retries: 1,
  workers: 1,          // sequential to avoid race on shared backend state
  fullyParallel: false,

  reporter: [
    ["list"],
    ["html", { outputFolder: "reports/playwright-html", open: "never" }],
    ["json", { outputFile: "reports/playwright-results.json" }],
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

  // webServer declarations let Playwright start servers automatically in CI.
  // Comment these out when you start servers manually.
  // webServer: [
  //   {
  //     command: "pnpm --filter web-admin dev",
  //     url: "http://localhost:3000",
  //     reuseExistingServer: !process.env.CI,
  //   },
  //   {
  //     command: "pnpm --filter web-customer dev",
  //     url: "http://localhost:3001",
  //     reuseExistingServer: !process.env.CI,
  //   },
  // ],
});
