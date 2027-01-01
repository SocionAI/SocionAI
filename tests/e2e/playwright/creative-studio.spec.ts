/**
 * E2E Playwright Verification: Prompt 37 Advanced AI Creative Studio, Brand Assets,
 * Enterprise Design Templates, Visual Design Editor & Multi-Tenant Isolation.
 */
import {
  expect,
  test,
  adminLogin,
  attachRuntimeErrorGuard,
  ensurePublicPlanAndCoupon,
  openCustomerAuthGate,
  registerCustomerPortalAccount,
  sensitivePortalOptions,
  clickPortalNav,
} from "./fixtures";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test.describe("Prompt 37 — AI Creative Studio & Brand Governance E2E", () => {
  test("Admin Creative Governance & System Templates", async ({ page }) => {
    const errors = attachRuntimeErrorGuard(page);
    await adminLogin(page);

    await clickPortalNav(page, "admin-nav", "creative_governance");
    await expect(page.getByTestId("admin-creative-studio-panel")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/sys_social_post/i)).toBeVisible({ timeout: 20_000 });

    expect(errors).toEqual([]);
  });

  test("Customer Brand Guidelines, AI Creative Wizard, Visual Editor & Tenant Isolation", async ({
    page,
    request,
    realApi,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    const stamp = Date.now();
    const { planCode, couponCode } = await ensurePublicPlanAndCoupon(request);

    // 1. Register Tenant A and subscribe to plan with Creative Studio entitlements
    const tenantAEmail = `cs-a-${stamp}@e2e.example.com`;
    await registerCustomerPortalAccount(page, {
      email: tenantAEmail,
      orgName: `Studio Alpha ${stamp}`,
    });

    await clickPortalNav(page, "customer-nav", "billing");
    await expect(page.getByTestId(`plan-card-${planCode}`)).toBeVisible({ timeout: 20_000 });
    await page.fill('[data-testid="checkout-coupon-input"]', couponCode);
    await page.click(`[data-testid="subscribe-plan-${planCode}"]`);
    await expect(page.getByTestId("billing-feedback")).toContainText("Subscribed cleanly", {
      timeout: 20_000,
    });

    // 2. Create Customer Business
    const bizName = `Harbor Roasters ${stamp}`;
    await clickPortalNav(page, "customer-nav", "businesses");
    await page.fill('[data-testid="business-name-input"]', bizName);
    await page.click('[data-testid="business-create-submit"]');
    await expect(page.getByTestId("business-feedback")).toContainText(bizName, {
      timeout: 20_000,
    });

    // 3. Navigate to AI Creative Studio -> Design Studio & Brand Assets
    await clickPortalNav(page, "customer-nav", "ai_studio");
    await page.getByRole("button", { name: /Design Studio & Brand Assets/i }).click();
    await expect(page.getByTestId("enterprise-creative-studio")).toBeVisible({ timeout: 20_000 });

    // 4. Create Customer Brand Guideline Kit
    await page.getByTestId("creative-subtab-brand_kits").click();
    const kitName = `Harbor Brand Kit ${stamp}`;
    await page.getByPlaceholder("e.g. Seasonal Retail Brand Kit").fill(kitName);
    await page.getByRole("button", { name: "Save Brand Kit" }).click();
    await expect(page.getByText(kitName)).toBeVisible({ timeout: 20_000 });

    // 5. Run AI Creative Generation Wizard and open in Visual Design Editor
    await page.getByTestId("creative-subtab-wizard").click();
    await page.getByRole("button", { name: "4. AI Model & Generate" }).click();
    await page.getByRole("button", { name: "Generate Creative Design" }).click();
    await expect(page.getByRole("button", { name: "Edit in Visual Editor" })).toBeVisible({
      timeout: 30_000,
    });
    await page.getByRole("button", { name: "Edit in Visual Editor" }).click();

    await expect(page.getByTestId("creative-visual-canvas")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("button", { name: "+ Shape" }).click();
    await page.getByRole("button", { name: "Save Design" }).click();
    await expect(page.getByText(/Saved creative/i)).toBeVisible({ timeout: 20_000 });

    await realApi.idle();

    // 6. Verify Tenant B isolation: register Tenant B and ensure Tenant A Brand Kit is invisible
    await page.click('[data-testid="customer-user-menu-trigger"]');
    await page.click('[data-testid="customer-logout-btn"]');
    await openCustomerAuthGate(page);
    await expect(page.getByTestId("customer-modal-submit")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("socion-brand-logo").first()).toBeVisible();
    await registerCustomerPortalAccount(page, {
      email: `cs-b-${stamp}@e2e.example.com`,
      orgName: `Studio Beta ${stamp}`,
    });
    await clickPortalNav(page, "customer-nav", "ai_studio");
    await page.getByRole("button", { name: /Design Studio & Brand Assets/i }).click();
    await page.getByTestId("creative-subtab-brand_kits").click();
    await expect(page.getByText(kitName)).toHaveCount(0);

    expect(errors).toEqual([]);
  });
});
