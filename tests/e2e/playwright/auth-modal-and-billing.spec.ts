import { expect, test } from "@playwright/test";

const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://127.0.0.1:3000";
const PARTNER_URL = process.env.PARTNER_URL ?? "http://127.0.0.1:3001";
const ADMIN_URL = process.env.ADMIN_URL ?? "http://127.0.0.1:3002";

test.describe("Auth Modal, Mode Switching, Draft Preservation & Protected Route Redirects", () => {
  test("Customer portal opens responsive AuthModal over landing, preserves draft across tab switch, and closes on Escape", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(String(err)));

    await page.goto(`${CUSTOMER_URL}/`, { waitUntil: "networkidle" });
    // Public landing content remains accessible
    await expect(page.locator("body")).toContainText(/SocionAI/i);

    // Direct protected route redirects into AuthModal
    await page.goto(`${CUSTOMER_URL}/dashboard`, { waitUntil: "networkidle" });
    await expect(page).toHaveURL(/auth=required/);
    const modal = page.getByTestId("customer-auth-modal");
    await expect(modal).toBeVisible();
    await expect(modal).toHaveAttribute("aria-modal", "true");

    // Enter email in Login tab, switch to Register tab, verify email preserved
    await page.getByTestId("customer-modal-identifier").fill("draft.user@example.com");
    await page.getByTestId("customer-tab-register").click();
    await expect(page.getByTestId("customer-modal-email")).toHaveValue("draft.user@example.com");

    // Terms & Privacy disclosures visible in Register
    await expect(modal).toContainText(/Terms of Service/i);
    await expect(modal).toContainText(/Privacy Policy/i);
    await expect(modal).toContainText(/15-day trial does not start at signup/i);

    // Switch to Forgot Password tab
    await page.getByTestId("customer-tab-reset").click();
    await expect(page.getByTestId("customer-reset-submit")).toBeVisible();

    // Escape closes modal
    await page.keyboard.press("Escape");
    await expect(modal).toBeHidden();
    expect(consoleErrors).toEqual([]);
  });

  test("Customer portal AuthModal works responsively on mobile viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${CUSTOMER_URL}/dashboard`, { waitUntil: "networkidle" });
    const modal = page.getByTestId("customer-auth-modal");
    await expect(modal).toBeVisible();
    const box = await modal.boundingBox();
    expect(box).not.toBeNull();
    expect((box?.width ?? 0) <= 390).toBe(true);
  });

  test("Partner portal opens AuthModal on protected redirect and preserves partner isolation", async ({
    page,
  }) => {
    await page.goto(`${PARTNER_URL}/customers`, { waitUntil: "networkidle" });
    await expect(page).toHaveURL(/auth=required/);
    const modal = page.getByTestId("partner-auth-modal");
    await expect(modal).toBeVisible();
    await expect(page.getByTestId("partner-tab-register")).toBeVisible();
    await page.getByTestId("partner-tab-register").click();
    await expect(modal).toContainText(/Agency \/ Partner Name/i);
  });

  test("Admin portal opens AuthModal on protected redirect with NO self-registration tab", async ({
    page,
  }) => {
    await page.goto(`${ADMIN_URL}/tenants`, { waitUntil: "networkidle" });
    await expect(page).toHaveURL(/auth=required/);
    const modal = page.getByTestId("admin-auth-modal");
    await expect(modal).toBeVisible();
    // STRICT: zero self-registration on Admin portal
    await expect(page.getByTestId("admin-tab-register")).toHaveCount(0);
    await expect(page.getByTestId("admin-tab-reset")).toBeVisible();
  });
});
