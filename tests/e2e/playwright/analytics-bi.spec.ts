import { clickPortalNav, expect, sensitivePortalOptions, test } from "./fixtures";
import { captureEvidence, loginSeed } from "./automation-browser-helpers";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test("Customer Analytics & BI unified dashboard, platform reports, and custom report builder", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "customer");

  await clickPortalNav(page, "customer-nav", "analytics");
  await expect(page.getByTestId("analytics-bi-workspace")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("analytics-metric-card-impressions")).toBeVisible({
    timeout: 30_000,
  });

  await page.getByTestId("analytics-sync-btn").click();
  await expect(page.getByText("Analytics rollup synchronization completed.")).toBeVisible({
    timeout: 30_000,
  });

  // Switch preset and verify cards render cleanly
  await page.getByTestId("analytics-preset-select").selectOption("last_7d");
  await expect(page.getByTestId("analytics-metric-card-impressions")).toBeVisible({
    timeout: 20_000,
  });

  // Platform-specific report
  await page.getByTestId("analytics-subtab-platforms").click();
  await page.getByTestId("platform-report-btn-gbp").click();
  await expect(page.getByText("Google Business Profile").first()).toBeVisible({ timeout: 20_000 });

  // Campaign BI, Content Performance, Agency & Locations tabs
  await page.getByTestId("analytics-subtab-campaigns").click();
  await expect(page.getByText("Budget vs Actual Spend, Leads & ROI (Read-Only)")).toBeVisible({
    timeout: 20_000,
  });

  await page.getByTestId("analytics-subtab-content").click();
  await expect(page.getByText("Top Performing Content & Reuse Candidates")).toBeVisible({
    timeout: 20_000,
  });

  await page.getByTestId("analytics-subtab-agency").click();
  await expect(page.getByText("Branch & Storefront Comparisons")).toBeVisible({
    timeout: 20_000,
  });

  // Custom Report Builder: Preview + Save
  await page.getByTestId("analytics-subtab-reports").click();
  await page.getByTestId("bi-report-name-input").fill(`E2E Executive BI ${Date.now()}`);
  await page.getByTestId("bi-preview-btn").click();
  await expect(page.getByTestId("bi-report-preview-box")).toBeVisible({ timeout: 20_000 });

  await page.getByTestId("bi-save-report-btn").click();
  await expect(page.getByText(/Saved custom report/i)).toBeVisible({ timeout: 20_000 });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p34-customer-analytics-bi.png", "customer");
  realApi.assertHealthy();
});

test("Admin Platform BI & Reporting cross-tenant overview", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "admin");

  await clickPortalNav(page, "admin-nav", "bi");
  await expect(page.getByTestId("admin-bi-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("admin-bi-orgs")).toBeVisible({ timeout: 20_000 });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p34-admin-platform-bi.png", "admin");
  realApi.assertHealthy();
});
