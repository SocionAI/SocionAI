import { expect, test } from "./fixtures";
import { PARTNER_URL } from "./fixtures";

test.describe("Partner Portal (:3001) — Public, Responsive & Auth Gate E2E", () => {
  test("renders landing page, public compliance pages, and accessible auth controls without overflow", async ({
    page,
    realApi,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(PARTNER_URL, { waitUntil: "networkidle" });
    await realApi.idle();

    await expect(page.getByText("SocionAI for Partners").first()).toBeVisible();
    await expect(page.locator('a[href="/privacy"]')).toBeVisible();

    const overflowDesktop = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(overflowDesktop).toBe(false);

    // Verify public sub-routes return clean UI without errors
    for (const path of ["/pricing", "/about", "/contact", "/status", "/privacy", "/terms", "/security"]) {
      await page.goto(`${PARTNER_URL}${path}`, { waitUntil: "networkidle" });
      await realApi.idle();
      const bodyLen = await page.evaluate(() => document.body.innerText.trim().length);
      expect(bodyLen).toBeGreaterThan(50);
    }

    // Verify auth gate accessibility & mobile portrait viewport (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(PARTNER_URL, { waitUntil: "networkidle" });
    await realApi.idle();

    const overflowMobile = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(overflowMobile).toBe(false);

    await page.getByRole("button", { name: "Sign In to SocionAI for Partners" }).click();
    await expect(page.getByLabel("Partner email")).toBeVisible();
    await expect(page.getByLabel("Password")).toBeVisible();

    realApi.assertHealthy();
  });
});
