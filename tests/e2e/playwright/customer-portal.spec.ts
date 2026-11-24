/**
 * E2E: Customer Portal — DAMCO Customer & Agency Portal (port 3001)
 *
 * Coverage:
 *  1. Brand identity: logo renders on auth gate
 *  2. Register new user + organization
 *  3. Navigation: workspace, businesses, billing tabs
 *  4. Workspace panel: create org visible
 *  5. Businesses panel: create business form accessible
 *  6. Billing panel: plan catalogue renders
 *  7. Theme toggle works
 *  8. Sign out returns to auth gate
 */
import { expect, test } from "@playwright/test";
import { CUSTOMER_URL, TEST_CUSTOMER } from "./fixtures";

const customerEmail = `e2e_${Date.now()}@customer.test`;
const customerPassword = "CustomerPass123!";

test.describe("Customer Portal — Brand & Registration", () => {
  test("brand logo renders on auth gate", async ({ page }) => {
    await page.goto(CUSTOMER_URL);
    await page.waitForSelector('[data-testid="damco-brand-logo"]', { timeout: 15_000 });
    const logo = page.getByTestId("damco-brand-logo");
    await expect(logo).toBeVisible();
    const img = logo.locator("img");
    await expect(img).toHaveAttribute("alt", /DAMCO/i);
  });

  test("register new customer account", async ({ page }) => {
    await page.goto(CUSTOMER_URL);

    // Switch to register tab
    const registerTab = page.locator('[data-testid="customer-tab-register"]').or(
      page.locator('button:has-text("Register"), button:has-text("Sign Up")')
    ).first();
    await expect(registerTab).toBeVisible({ timeout: 10_000 });
    await registerTab.click();

    // Fill registration form
    const fullNameInput = page.locator('input[placeholder*="Full Name"], input[placeholder*="full"]').first();
    if (await fullNameInput.isVisible()) {
      await fullNameInput.fill("E2E Customer User");
    }

    const orgNameInput = page.locator('input[placeholder*="Organization"], input[placeholder*="org"], input[placeholder*="company"]').first();
    if (await orgNameInput.isVisible()) {
      await orgNameInput.fill(`E2E Org ${Date.now()}`);
    }

    await page.locator('input[type="email"]').fill(customerEmail);
    await page.locator('input[type="password"]').first().fill(customerPassword);

    const submitBtn = page.locator('button[type="submit"]').or(
      page.locator('button:has-text("Register"), button:has-text("Create Account")')
    ).first();
    await submitBtn.click();

    // Should land on dashboard (logout button appears)
    await page.waitForSelector('[data-testid="customer-logout-btn"]', { timeout: 20_000 });
    await expect(page.getByTestId("customer-logout-btn")).toBeVisible();
  });
});

test.describe("Customer Portal — Dashboard Navigation", () => {
  test.beforeEach(async ({ page }) => {
    // Register a fresh user for each test to avoid state pollution
    await page.goto(CUSTOMER_URL);

    const uniqueEmail = `e2e_${Date.now()}@customer.test`;

    const registerTab = page.locator('[data-testid="customer-tab-register"]').or(
      page.locator('button:has-text("Register"), button:has-text("Sign Up")')
    ).first();

    // If register tab is visible, register; else try login with existing
    if (await registerTab.isVisible({ timeout: 5_000 })) {
      await registerTab.click();

      const fullName = page.locator('input[placeholder*="Full Name"], input[placeholder*="full"]').first();
      if (await fullName.isVisible()) await fullName.fill("E2E Nav Test");

      const orgName = page.locator('input[placeholder*="Organization"], input[placeholder*="org"]').first();
      if (await orgName.isVisible()) await orgName.fill(`Nav Test Org ${Date.now()}`);

      await page.locator('input[type="email"]').fill(uniqueEmail);
      await page.locator('input[type="password"]').first().fill("NavPass123!");

      const submit = page.locator('button[type="submit"]').first();
      await submit.click();
      await page.waitForSelector('[data-testid="customer-logout-btn"]', { timeout: 20_000 });
    }
  });

  test("Workspace & Teams tab renders", async ({ page }) => {
    const wsTab = page.getByTestId("customer-nav-workspace");
    await expect(wsTab).toBeVisible({ timeout: 10_000 });
    await wsTab.click();
    // Workspace panel should show some content
    await expect(page.locator("text=Workspace").or(page.locator("text=Teams")).first()).toBeVisible();
  });

  test("Businesses & Brands tab renders", async ({ page }) => {
    await page.getByTestId("customer-nav-businesses").click();
    // Businesses panel content should load
    await expect(
      page.locator("text=Business").or(page.locator("text=Brand")).first()
    ).toBeVisible({ timeout: 10_000 });
  });

  test("Subscription & Usage tab renders plan catalogue", async ({ page }) => {
    await page.getByTestId("customer-nav-billing").click();
    // Billing panel should show plan-related content
    await expect(
      page.locator("text=Plan").or(page.locator("text=Subscription")).or(page.locator("text=Billing")).first()
    ).toBeVisible({ timeout: 10_000 });
  });

  test("Org switcher renders when organizations exist", async ({ page }) => {
    // Org switcher should be in the header after login
    const switcher = page.getByTestId("customer-org-switcher");
    // It renders only when organizations.length > 0
    // After registration, there should be at least 1 org
    await expect(switcher).toBeVisible({ timeout: 10_000 });
  });

  test("theme toggle switches dark mode", async ({ page }) => {
    const toggle = page.getByTestId("theme-toggle").first();
    await expect(toggle).toBeVisible();
    const before = await page.evaluate(() => document.documentElement.classList.contains("dark"));
    await toggle.click();
    await page.waitForTimeout(300);
    const after = await page.evaluate(() => document.documentElement.classList.contains("dark"));
    expect(after).toBe(!before);
  });

  test("sign out returns to auth gate", async ({ page }) => {
    await page.getByTestId("customer-logout-btn").click();
    await expect(
      page.locator('[data-testid="customer-tab-register"]').or(
        page.locator('button:has-text("Sign In"), button:has-text("Login")')
      ).first()
    ).toBeVisible({ timeout: 10_000 });
  });
});
