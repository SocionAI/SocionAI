import {
  API_URL,
  CUSTOMER_URL,
  PARTNER_URL,
  completeEmailOtpChallengeIfPrompted,
  expect,
  openCustomerAuthGate,
  test,
} from "./fixtures";
import { completePortalCaptcha } from "./portal-captcha";
import { seedAccount } from "./portal-runtime";

test.describe("Partner Portal (:3001) — Public, Responsive & Auth Gate E2E", () => {
  test("renders landing page, public compliance pages, and accessible auth controls without overflow", async ({
    page,
    realApi,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(PARTNER_URL, { waitUntil: "networkidle" });
    await realApi.idle();

    await expect(
      page.getByRole("heading", { level: 1, name: /SocionAI for Partners/i }),
    ).toBeVisible();
    await expect(page.locator('footer a[href="/privacy"]')).toBeVisible();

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
    await expect(page.getByTestId("partner-modal-identifier")).toBeVisible();
    await expect(page.getByTestId("partner-modal-password")).toBeVisible();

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
    await page.fill('[data-testid="partner-modal-identifier"]', creds.email);
    await page.fill('[data-testid="partner-modal-password"]', creds.password);
    await completePortalCaptcha(page);
    await page.click('[data-testid="partner-modal-submit"]');
    await completeEmailOtpChallengeIfPrompted(page, creds.email, "partner");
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
      data: {
        access_token?: string;
        default_organization_id?: string;
        otp_required?: boolean;
        challenge_token?: string;
      };
    };
    if (!body.data.otp_required && body.data.access_token && body.data.default_organization_id) {
      return {
        token: body.data.access_token,
        organizationId: body.data.default_organization_id,
      };
    }
    const challengeToken = body.data.challenge_token;
    expect(challengeToken, "challenge_token must be returned when otp_required=true").toBeTruthy();
    const mailInboxUrl = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
    let code = "";
    for (let attempt = 0; attempt < 10; attempt += 1) {
      const mResp = await request.get(`${mailInboxUrl}/api/v1/messages`).catch(() => null);
      if (mResp && mResp.ok()) {
        const payload = (await mResp.json()) as {
          messages?: Array<{ ID?: string; To?: Array<{ Address?: string }>; Snippet?: string }>;
        };
        const matchMsg = (payload.messages ?? []).find((m) =>
          (m.To ?? []).some((t) => t.Address?.toLowerCase() === creds.email.toLowerCase()),
        );
        if (matchMsg?.ID) {
          const detailResp = await request.get(`${mailInboxUrl}/api/v1/message/${matchMsg.ID}`).catch(() => null);
          const text = detailResp && detailResp.ok()
            ? ((await detailResp.json()) as { Text?: string }).Text ?? ""
            : matchMsg.Snippet ?? "";
          const m = text.match(/\b(\d{6})\b/);
          if (m) {
            code = m[1]!;
            break;
          }
        }
      }
      await new Promise((r) => setTimeout(r, 400));
    }
    expect(code, "DEV Mailpit login OTP code must arrive").toMatch(/^\d{6}$/);
    const verifyRes = await request.post(`${API_URL}/api/v1/auth/challenge/verify-otp`, {
      data: {
        challenge_token: challengeToken,
        channel: "email",
        otp_code: code,
      },
    });
    expect(verifyRes.status(), "OTP verification must complete login").toBe(200);
    const verifiedBody = (await verifyRes.json()) as {
      data: { access_token: string; default_organization_id: string };
    };
    return {
      token: verifiedBody.data.access_token,
      organizationId: verifiedBody.data.default_organization_id,
    };
  }

  test("anonymous visitors never see the partner workspace", async ({ page, realApi }) => {
    // A deep link into a partner-only route must land on the public gate, never the workspace.
    await page.goto(`${PARTNER_URL}/payouts`, { waitUntil: "networkidle" });
    await realApi.idle();

    await expect(page.getByTestId("partner-access-denied")).toHaveCount(0);
    await expect(page.getByTestId("partner-nav-overview")).toHaveCount(0);
    await expect(
      page.getByRole("heading", { level: 1, name: /SocionAI for Partners/i }),
    ).toBeVisible();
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
    await page.fill('[data-testid="customer-modal-identifier"]', customer.email);
    await page.fill('[data-testid="customer-modal-password"]', customer.password);
    await completePortalCaptcha(page);
    await page.click('[data-testid="customer-modal-submit"]');
    await completeEmailOtpChallengeIfPrompted(page, customer.email, "customer");
    await page.waitForSelector('[data-testid="customer-user-menu-trigger"]', { timeout: 20_000 });
    await realApi.idle();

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
