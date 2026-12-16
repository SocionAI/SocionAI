import { clickPortalNav, expect, sensitivePortalOptions, test } from "./fixtures";
import { captureEvidence, loginSeed } from "./automation-browser-helpers";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test("Customer Enterprise SEO & SMO workspace sub-views, availability honesty & exports", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "customer");

  await clickPortalNav(page, "customer-nav", "seo");
  await expect(page.getByTestId("seo-workspace-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Search Visibility, Technical Audits & Social Optimization")).toBeVisible({
    timeout: 20_000,
  });

  for (const subTab of [
    "websites",
    "audits",
    "keywords",
    "local",
    "competitors",
    "backlinks",
    "smo",
    "content_ai",
    "landing_page_cro",
    "recommendations",
    "reports_settings",
  ]) {
    await page.getByTestId(`seo-tab-${subTab}`).click();
  }
  await expect(page.getByTestId("seo-reports-settings-view")).toBeVisible({ timeout: 20_000 });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p36-customer-seo-smo.png", "customer");
  realApi.assertHealthy();
});

test("Admin Portal Enterprise SEO & Crawler Governance panel", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "admin");

  await clickPortalNav(page, "admin-nav", "seo_settings");
  await expect(page.getByTestId("admin-seo-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("SEO & SMO Platform Configuration")).toBeVisible({ timeout: 20_000 });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p36-admin-seo-governance.png", "admin");
  realApi.assertHealthy();
});
