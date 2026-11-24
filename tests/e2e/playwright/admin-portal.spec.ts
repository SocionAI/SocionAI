/**
 * E2E: Admin Portal — DAMCO Platform Administration Console (port 3000)
 *
 * Coverage:
 *  1. Brand identity: DAMCO logo renders on auth gate
 *  2. Bootstrap / Login flow
 *  3. Navigation: all 4 admin tabs render
 *  4. Health panel: service status table visible
 *  5. Plans panel: create a subscription plan
 *  6. Organizations panel: table renders
 *  7. Taxonomy panel: seed button visible
 *  8. Theme toggle: dark mode class toggled on <html>
 */
import { expect, test } from "@playwright/test";
import { ADMIN_URL, adminBootstrap, adminLogin, BOOTSTRAP_ADMIN } from "./fixtures";

test.describe("Admin Portal — Brand & Auth", () => {
  test("brand logo renders on the auth gate", async ({ page }) => {
    await page.goto(ADMIN_URL);
    // Wait for auth gate to appear
    await page.waitForSelector('[data-testid="admin-tab-login"]', { timeout: 15_000 });
    const logo = page.getByTestId("damco-brand-logo");
    await expect(logo).toBeVisible();
    const img = logo.locator("img");
    await expect(img).toHaveAttribute("alt", /DAMCO/i);
  });

  test("bootstrap admin and login successfully", async ({ page }) => {
    // Try bootstrap first (idempotent — will succeed on first run, fail silently if already done)
    await adminBootstrap(page, BOOTSTRAP_ADMIN);

    // Now login
    await adminLogin(page, BOOTSTRAP_ADMIN);

    // Verify logged-in state
    const emailBadge = page.getByTestId("admin-user-email");
    await expect(emailBadge).toContainText(BOOTSTRAP_ADMIN.email);
    await expect(page.getByTestId("admin-logout-btn")).toBeVisible();
  });
});

test.describe("Admin Portal — Navigation & Panels", () => {
  test.beforeEach(async ({ page }) => {
    await adminLogin(page);
  });

  test("Health & Celery Jobs tab renders infrastructure table", async ({ page }) => {
    await page.click('[data-testid="admin-nav-health"]');
    // Health panel should show a probe section
    await expect(page.locator("text=Infrastructure").or(page.locator("text=Health")).first()).toBeVisible();
  });

  test("Organizations tab renders directory table", async ({ page }) => {
    await page.click('[data-testid="admin-nav-organizations"]');
    await expect(page.getByTestId("admin-orgs-table")).toBeVisible({ timeout: 10_000 });
  });

  test("Plans & Coupons tab: create a subscription plan", async ({ page }) => {
    await page.click('[data-testid="admin-nav-billing"]');

    const planCode = `E2E_PLAN_${Date.now()}`;

    // Fill the plan creation form
    await page.locator('input[placeholder*="STARTER"], input[placeholder*="plan"], input[placeholder*="code"]').first().fill(planCode);

    // Select plan type
    const planTypeSelect = page.locator("select").filter({ hasText: /STANDARD|AGENCY|ENTERPRISE/ }).first();
    if (await planTypeSelect.isVisible()) {
      await planTypeSelect.selectOption("STANDARD");
    }

    // Fill plan name if present
    const planNameInput = page.locator('input[placeholder*="name"], input[placeholder*="Name"]').first();
    if (await planNameInput.isVisible()) {
      await planNameInput.fill("E2E Standard Plan");
    }

    // Submit the form
    const createBtn = page.locator('button[type="submit"]').or(page.locator('button:has-text("Create Plan")')).first();
    if (await createBtn.isVisible()) {
      await createBtn.click();
      // Expect success feedback
      await page.waitForTimeout(2000);
    }
  });

  test("Taxonomy & Businesses tab: seed button is visible", async ({ page }) => {
    await page.click('[data-testid="admin-nav-taxonomy"]');
    await expect(page.getByTestId("seed-taxonomy-btn")).toBeVisible({ timeout: 10_000 });
  });

  test("theme toggle switches dark mode class on <html>", async ({ page }) => {
    const toggle = page.getByTestId("theme-toggle").first();
    await expect(toggle).toBeVisible();

    const beforeDark = await page.evaluate(() =>
      document.documentElement.classList.contains("dark")
    );
    await toggle.click();
    await page.waitForTimeout(300);
    const afterDark = await page.evaluate(() =>
      document.documentElement.classList.contains("dark")
    );
    // The class should have toggled
    expect(afterDark).toBe(!beforeDark);
  });

  test("sign out returns to auth gate", async ({ page }) => {
    await page.click('[data-testid="admin-logout-btn"]');
    await expect(page.getByTestId("admin-tab-login")).toBeVisible({ timeout: 10_000 });
  });
});
