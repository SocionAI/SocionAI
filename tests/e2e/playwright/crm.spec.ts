import { clickPortalNav, expect, sensitivePortalOptions, test } from "./fixtures";
import { captureEvidence, loginSeed } from "./automation-browser-helpers";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test("Customer Enterprise CRM workspace tabs, contacts, leads, pipelines & settings", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "customer");

  await clickPortalNav(page, "customer-nav", "crm");
  await expect(page.getByTestId("crm-workspace-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Enterprise CRM & Lifecycle")).toBeVisible({ timeout: 20_000 });

  for (const subTab of [
    "contacts",
    "companies",
    "leads",
    "pipelines",
    "activities",
    "segments",
    "import_export",
    "settings",
  ]) {
    await page.getByTestId(`crm-subtab-${subTab}`).click();
  }
  await expect(page.getByText("Lifecycle Stages, Tags, Custom Fields & AI Governance")).toBeVisible({
    timeout: 20_000,
  });

  // Setup & Settings Hub (all channels, CRM connectors, BYOK & SEO backlink config)
  await page.getByTestId("crm-open-setup-hub-btn").click();
  await expect(page.getByTestId("workspace-setup-hub")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("setup-step-social_oauth_channels")).toBeVisible({
    timeout: 20_000,
  });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p35-customer-crm.png", "customer");
  realApi.assertHealthy();
});

test("Admin Portal Enterprise CRM cross-tenant governance overview", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "admin");

  await clickPortalNav(page, "admin-nav", "crm_governance");
  await expect(page.getByTestId("admin-crm-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("admin-crm-orgs")).toBeVisible({ timeout: 20_000 });

  await clickPortalNav(page, "admin-nav", "service_setup");
  await expect(page.getByTestId("admin-service-setup-panel")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("admin-setup-edit-google_oauth")).toBeVisible({ timeout: 20_000 });

  await realApi.idle();
  await captureEvidence(page, realApi, testInfo, "p35-admin-crm-governance.png", "admin");
  realApi.assertHealthy();
});
