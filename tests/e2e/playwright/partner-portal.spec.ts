import { API_URL, CUSTOMER_URL, expect, openCustomerAuthGate, test } from "./fixtures";
import { PARTNER_URL } from "./fixtures";
import { seedAccount } from "./portal-runtime";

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

/**
 * Partner Portal authorization boundary (three-experience separation).
 *
 * The Partner Portal serves registered partners only. These checks pin the boundary
 * at both ends: a customer or administrator identity must never reach the Partner
 * workspace, and partner credentials must not reach partner data of a client tenant.
 */
test.describe("Partner Portal (:3001) — Partner authorization boundary", () => {
  const partner = seedAccount("partner");
  const customer = seedAccount("customer");
  const admin = seedAccount("admin");

  async function signInOnPartnerGate(
    page: import("@playwright/test").Page,
    creds: { email: string; password: string },
  ): Promise<void> {
    await page.goto(PARTNER_URL, { waitUntil: "networkidle" });
    await page.getByRole("button", { name: "Sign In to SocionAI for Partners" }).click();
    await page.waitForSelector('[data-testid="partner-tab-login"]', { timeout: 20_000 });
    await page.fill('[data-testid="partner-login-email"]', creds.email);
    await page.fill('[data-testid="partner-login-password"]', creds.password);
    await page.click('[data-testid="partner-login-submit"]');
  }

  async function apiLogin(
    request: import("@playwright/test").APIRequestContext,
    creds: { email: string; password: string },
  ): Promise<{ token: string; organizationId: string }> {
    const res = await request.post(`${API_URL}/api/v1/auth/login`, {
      data: { email: creds.email, password: creds.password },
    });
    expect(res.status(), "seeded account must authenticate").toBe(200);
    const body = (await res.json()) as {
      data: { access_token: string; default_organization_id: string };
    };
    return {
      token: body.data.access_token,
      organizationId: body.data.default_organization_id,
    };
  }

  test("anonymous visitors never see the partner workspace", async ({ page, realApi }) => {
    // A deep link into a partner-only route must land on the public gate, never the workspace.
    await page.goto(`${PARTNER_URL}/payouts`, { waitUntil: "networkidle" });
    await realApi.idle();

    await expect(page.getByTestId("partner-access-denied")).toHaveCount(0);
    await expect(page.getByTestId("partner-nav-overview")).toHaveCount(0);
    await expect(page.getByText("SocionAI for Partners").first()).toBeVisible();
    realApi.assertHealthy();
  });

  test("a customer identity is refused by the partner sign-in gate", async ({ page, realApi }) => {
    await signInOnPartnerGate(page, customer);

    const error = page.getByTestId("partner-auth-error");
    await expect(error).toBeVisible({ timeout: 20_000 });
    await expect(error).toContainText("not a partner account");
    await expect(page.getByTestId("partner-nav-overview")).toHaveCount(0);
    realApi.assertHealthy();
  });

  test("a browser holding only a customer session never renders the partner workspace", async ({
    page,
    realApi,
  }) => {
    // Session cookies are shared across localhost ports, so a customer session opened
    // on the workspace portal is exactly what an over-permissive partner portal leaks.
    await page.goto(CUSTOMER_URL, { waitUntil: "networkidle" });
    await openCustomerAuthGate(page);
    await page.waitForSelector('[data-testid="customer-tab-login"]', { timeout: 20_000 });
    await page.click('[data-testid="customer-tab-login"]');
    await page.fill('[data-testid="customer-login-email"]', customer.email);
    await page.fill('[data-testid="customer-login-password"]', customer.password);
    await page.click('[data-testid="customer-login-submit"]');
    await page.waitForSelector('[data-testid="customer-user-menu-trigger"]', { timeout: 20_000 });

    await page.goto(`${PARTNER_URL}/payouts`, { waitUntil: "networkidle" });
    await realApi.idle();

    await expect(page.getByTestId("partner-access-denied")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("partner-nav-overview")).toHaveCount(0);
    await expect(page.getByTestId("partner-orgs-table")).toHaveCount(0);
    realApi.assertHealthy();
  });

  test("an administrator identity is refused by the partner portal", async ({ page, realApi }) => {
    await signInOnPartnerGate(page, admin);

    const error = page.getByTestId("partner-auth-error");
    await expect(error).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("partner-nav-overview")).toHaveCount(0);
    realApi.assertHealthy();
  });

  test("partner credentials open the partner workspace", async ({ page, realApi }) => {
    await signInOnPartnerGate(page, partner);

    await expect(page.getByTestId("partner-nav-overview")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("partner-access-denied")).toHaveCount(0);
    realApi.assertHealthy();
  });

  test("a customer session is denied by the partner workspace APIs", async ({ request }) => {
    const session = await apiLogin(request, customer);

    const res = await request.get(`${API_URL}/api/v1/engagement/partner/payouts`, {
      headers: {
        Authorization: `Bearer ${session.token}`,
        "X-Organization-ID": session.organizationId,
      },
    });

    expect(res.status()).toBe(403);
    const body = (await res.json()) as { error?: { code?: string } };
    expect(body.error?.code).toBe("PARTNER_ACCESS_DENIED");
  });

  test("a partner session cannot read another tenant's partner data", async ({ request }) => {
    const partnerSession = await apiLogin(request, partner);
    const clientSession = await apiLogin(request, customer);

    const res = await request.get(`${API_URL}/api/v1/engagement/partner/payouts`, {
      headers: {
        Authorization: `Bearer ${partnerSession.token}`,
        "X-Organization-ID": clientSession.organizationId,
      },
    });

    expect([403, 404]).toContain(res.status());
    expect(res.ok()).toBe(false);
  });
});
