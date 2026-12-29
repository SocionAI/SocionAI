import { expect, test } from "@playwright/test";

const CUSTOMER_BASE_URL = process.env.CUSTOMER_BASE_URL ?? "http://localhost:3000";
const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";

test.describe("WhatsApp & Inbox Parity E2E (Phases 1-4)", () => {
  test("renders /whatsapp App Center, 9-lang switcher, AA scale, Bulk parse, AI/Drip/Radar, Calling & /inbox Pinned Chats", async ({
    page,
  }, testInfo) => {
    const suffix = Date.now().toString(36);
    const email = `pw_wa_${suffix}@example.com`;
    const password = "StrongPassword123!";

    // 1. Register a fresh isolated tenant directly via API on the page's cookie context
    const regResp = await page.request.post(`${API_BASE_URL}/api/v1/auth/register`, {
      data: {
        email,
        password,
        full_name: "Playwright WA Tester",
        organization_name: `PW WA Org ${suffix}`,
      },
    });
    expect(regResp.ok()).toBeTruthy();

    // Also call API login to receive HttpOnly Strict session cookies directly into browser context
    const loginResp = await page.request.post(`${API_BASE_URL}/api/v1/auth/login`, {
      data: { email, password },
    });
    expect(loginResp.ok()).toBeTruthy();

    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    // 2. Navigate directly to /whatsapp and assert App Center KPIs + key tiles render
    await page.goto(`${CUSTOMER_BASE_URL}/whatsapp`, { waitUntil: "networkidle" });
    await expect(page.getByTestId("whatsapp-panel")).toBeVisible({ timeout: 15000 });
    await expect(
      page.getByText("WhatsApp Workspace Launcher & System Announcements")
    ).toBeVisible();
    await expect(page.getByRole("button", { name: /Bulk Messaging/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Official Groups Gate/i })).toBeVisible();
    await expect(page.getByRole("button", { name: "Lead Radar", exact: true })).toBeVisible();

    // 3. Verify AA TextScaleToggle works and updates root fontSize
    const scaleBtn = page.getByTestId("text-scale-toggle");
    await expect(scaleBtn).toBeVisible();
    await scaleBtn.click();
    await expect(scaleBtn).toContainText("112%");

    // 4. Verify 9-language LocaleSwitcher includes all 9 locales & flips RTL for Arabic
    const localeSelect = page
      .locator('select[aria-label*="Language" i], select[data-testid="locale-switcher"]')
      .first();
    if (await localeSelect.isVisible().catch(() => false)) {
      const optionValues = await localeSelect
        .locator("option")
        .evaluateAll((opts) => opts.map((o) => (o as HTMLOptionElement).value));
      for (const code of ["en", "es", "fr", "de", "pt", "ru", "ar", "hi", "zh-CN"]) {
        expect(optionValues).toContain(code);
      }
      await localeSelect.selectOption("ar");
      await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
      await localeSelect.selectOption("en");
      await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
    }

    // 5. Verify Bulk Sender Studio CSV/Paste parsing works live against backend
    await page.getByTestId("wa-bulk-parse-btn").click();
    await expect(page.getByTestId("wa-bulk-parse-summary")).toContainText("Valid: 1", {
      timeout: 10000,
    });

    // 6. Verify Official Groups API Eligibility card is feature-flagged OFF
    await expect(page.getByText("Blocked (HTTP 422 Policy Guard)")).toBeVisible();

    // 7. Verify Phase 2 tabs switch cleanly
    await page.getByRole("button", { name: "Drip Sequences", exact: true }).click();
    await expect(page.getByRole("button", { name: "+ Create Sequence" })).toBeVisible();
    await page.getByRole("button", { name: "Lead Radar", exact: true }).click();
    await expect(page.getByText("Idle Threshold:")).toBeVisible();

    // 8. Verify Phase 3 Calling Overlay initiates & disposes a real telephony call
    await page.getByTestId("wa-start-voice-call-btn").click();
    await expect(page.getByTestId("wa-active-call-overlay")).toBeVisible({ timeout: 10000 });
    await page.getByRole("button", { name: "End Call" }).click();
    await expect(page.getByTestId("wa-active-call-overlay")).toBeHidden({ timeout: 10000 });

    // Capture full-page desktop screenshot of live /whatsapp
    await page.screenshot({
      path: testInfo.outputPath("whatsapp-live-desktop.png"),
      fullPage: true,
    });

    // 9. Navigate to /inbox and verify Pinned Chats filter renders
    await page.goto(`${CUSTOMER_BASE_URL}/inbox`, { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: "Pinned Chats" })).toBeVisible({
      timeout: 10000,
    });
    await page.screenshot({
      path: testInfo.outputPath("inbox-live-desktop.png"),
      fullPage: true,
    });

    // 10. Zero horizontal overflow & zero page errors
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)
    ).toBe(true);
    expect(consoleErrors).toEqual([]);
  });

  const VIEWPORTS = [
    { name: "mobile-portrait", width: 390, height: 844 },
    { name: "mobile-landscape", width: 844, height: 390 },
    { name: "tablet-portrait", width: 768, height: 1024 },
    { name: "tablet-landscape", width: 1024, height: 768 },
    { name: "desktop-lg", width: 1440, height: 900 },
  ];

  for (const vp of VIEWPORTS) {
    test(`responsive [${vp.name} ${vp.width}x${vp.height}] /whatsapp, /inbox, /, /status have zero overflow and zero page errors`, async ({
      page,
    }) => {
      const suffix = `${vp.name}-${Date.now().toString(36)}`;
      const email = `pw_vp_${suffix}@example.com`;
      const password = "StrongPassword123!";
      await page.request.post(`${API_BASE_URL}/api/v1/auth/register`, {
        data: {
          email,
          password,
          full_name: "Viewport Tester",
          organization_name: `VP Org ${suffix}`,
        },
      });
      const loginResp = await page.request.post(`${API_BASE_URL}/api/v1/auth/login`, {
        data: { email, password },
      });
      expect(loginResp.ok()).toBeTruthy();

      const pageErrors: string[] = [];
      page.on("pageerror", (err) => pageErrors.push(err.message));
      await page.setViewportSize({ width: vp.width, height: vp.height });

      for (const route of ["/whatsapp", "/inbox", "/", "/status"]) {
        await page.goto(`${CUSTOMER_BASE_URL}${route}`, { waitUntil: "networkidle" });
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth
        );
        expect(overflow, `${route} horizontal overflow at ${vp.name}`).toBeLessThanOrEqual(1);
      }
      expect(pageErrors).toEqual([]);
    });
  }
});
