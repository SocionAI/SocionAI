import { clickPortalNav, expect, sensitivePortalOptions, test } from "./fixtures";
import { loginSeed } from "./automation-browser-helpers";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test("Landing Page CRO UI, Automation Preset creation, and Portrait/Landscape responsiveness", async ({
  page,
  realApi,
}) => {
  await loginSeed(page, realApi, "customer");

  // 1. Verify SEO -> Landing Page CRO view & Portrait/Landscape responsiveness
  await clickPortalNav(page, "customer-nav", "seo");
  await expect(page.getByTestId("seo-workspace-panel")).toBeVisible({ timeout: 30_000 });
  await page.getByTestId("seo-tab-landing_page_cro").click();
  await expect(page.getByTestId("landing-page-cro-view")).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("#cro-landing-url")).toBeVisible();
  await expect(page.getByTestId("run-landing-page-cro-btn")).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  const portraitOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(portraitOverflow).toBe(false);

  await page.setViewportSize({ width: 1280, height: 800 });
  const landscapeOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(landscapeOverflow).toBe(false);

  // 2. Verify Automation -> Landing Page CRO 1-click preset creates an active workflow
  await clickPortalNav(page, "customer-nav", "automations");
  await expect(page.getByTestId("open-landing-page-cro-preset-btn")).toBeVisible({ timeout: 30_000 });
  await page.getByTestId("open-landing-page-cro-preset-btn").click();
  await expect(page.getByRole("dialog")).toBeVisible({ timeout: 10_000 });

  await page.getByPlaceholder("https://example.com/landing").fill("https://example.com/e2e-cro");
  const createRespPromise = page.waitForResponse(
    (resp) =>
      resp.url().includes("/api/v1/automations/presets/landing-page-cro") &&
      resp.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Create CRO Workflow" }).click();
  const createResp = await createRespPromise;
  expect(createResp.status()).toBe(201);

  await realApi.idle();
  realApi.assertHealthy();
});
