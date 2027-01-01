/**
 * Playwright shared fixtures, auth helpers, runtime console monitors,
 * and evidence screenshot capture utilities for SocionAI E2E tests.
 */
import fs from "node:fs";
import path from "node:path";
import { test as base, expect, type Page, type APIRequestContext } from "@playwright/test";
import {
  clickPortalNav,
  isolatedPortalWorkflows,
  observeRealApi,
  runtimeErrors,
  seedAccount,
  settlePortalPage,
  visibleTestId,
  type PortalRuntime,
} from "./portal-runtime";
import { completePortalCaptcha } from "./portal-captcha";

export { clickPortalNav, expect, visibleTestId };

export interface AdminCredentials {
  email: string;
  password: string;
}

export const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://localhost:3000";
export const PARTNER_URL = process.env.PARTNER_URL ?? "http://localhost:3001";
export const ADMIN_URL = process.env.ADMIN_URL ?? "http://localhost:3002";
export const API_URL = process.env.API_URL ?? "http://localhost:8000";
export const SCREENSHOT_DIR = path.resolve(
  process.cwd(),
  process.env.E2E_REPORT_DIR ?? "reports/e2e/evidence",
  "screenshots"
);

const seededAdmin = isolatedPortalWorkflows() ? seedAccount("admin") : undefined;
export const BOOTSTRAP_ADMIN: AdminCredentials = {
  email: process.env.E2E_ADMIN_EMAIL ?? seededAdmin?.email ?? "admin@socionai.example.com",
  password: process.env.E2E_ADMIN_PASSWORD ?? seededAdmin?.password ?? "AdminPass123!",
};

/** Ensure screenshot directory exists and capture full-viewport evidence PNG. */
export async function saveEvidenceScreenshot(page: Page, filename: string): Promise<void> {
  await settlePortalPage(page);
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, filename),
    fullPage: true,
    animations: "disabled",
  });
}

/** Attach listeners failing if uncaught page errors or console errors appear. */
export function attachRuntimeErrorGuard(page: Page): string[] {
  return runtimeErrors(page);
}

export async function fillCredentialInput(page: Page, selector: string, value: string): Promise<void> {
  try {
    await page.evaluate(({ selector, value }) => {
      const input = document.querySelector<HTMLInputElement>(selector);
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      if (!input || !setter) throw new Error("Credential control is unavailable.");
      setter.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }, { selector, value });
  } catch {
    throw new Error("Credential entry failed; sensitive action details were removed.");
  }
}

/** Complete mandatory login OTP challenge using local DEV Mailpit capture (:8025). */
export async function completeEmailOtpChallengeIfPrompted(
  page: Page,
  targetEmail: string,
  portal: "admin" | "customer" | "partner",
): Promise<void> {
  const otpInput = page.getByTestId(`${portal}-email-otp-digit-0`);
  const visible = await otpInput.waitFor({ state: "visible", timeout: 4000 }).then(() => true).catch(() => false);
  if (!visible) return;
  const mailInboxUrl = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
  let code = "";
  for (let attempt = 0; attempt < 10; attempt += 1) {
    const resp = await page.request.get(`${mailInboxUrl}/api/v1/messages`).catch(() => null);
    if (resp && resp.ok()) {
      const payload = (await resp.json()) as {
        messages?: Array<{
          ID?: string;
          Subject?: string;
          To?: Array<{ Address?: string }>;
          Snippet?: string;
        }>;
      };
      const matchMsg = (payload.messages ?? []).find((m) =>
        (m.To ?? []).some((t) => t.Address?.toLowerCase() === targetEmail.toLowerCase()),
      );
      if (matchMsg?.ID) {
        const detailResp = await page.request.get(`${mailInboxUrl}/api/v1/message/${matchMsg.ID}`).catch(() => null);
        const body = detailResp && detailResp.ok()
          ? ((await detailResp.json()) as { Text?: string }).Text ?? ""
          : matchMsg.Snippet ?? "";
        const m = body.match(/\b(\d{6})\b/);
        if (m) {
          code = m[1]!;
          break;
        }
      }
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  if (!code) throw new Error("DEV Mailpit login OTP code did not arrive.");
  for (let i = 0; i < 6; i += 1) {
    await page.getByTestId(`${portal}-email-otp-digit-${i}`).fill(code[i]!);
  }
  await page.getByTestId(`${portal}-modal-submit`).click();
}

/** Navigate to Admin Portal and sign in as Platform Administrator. */
export async function adminLogin(page: Page, creds = BOOTSTRAP_ADMIN): Promise<void> {
  await settlePortalPage(page);
  await page.goto(ADMIN_URL);
  const adminSignInBtn = page.getByTestId("admin-landing-signin-btn");
  await Promise.race([
    page.waitForSelector('[data-testid="admin-tab-login"]', { timeout: 20_000 }).catch(() => null),
    adminSignInBtn.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
  ]);
  if (await adminSignInBtn.isVisible().catch(() => false)) {
    await adminSignInBtn.click();
  }
  await page.waitForSelector('[data-testid="admin-tab-login"]', { timeout: 20_000 });
  await page.click('[data-testid="admin-tab-login"]');
  await fillCredentialInput(page, '[data-testid="admin-modal-identifier"]', creds.email);
  await fillCredentialInput(page, '[data-testid="admin-modal-password"]', creds.password);
  await completePortalCaptcha(page);
  await page.click('[data-testid="admin-modal-submit"]');
  await completeEmailOtpChallengeIfPrompted(page, creds.email, "admin");
  await page.waitForSelector('[data-testid="admin-user-menu-trigger"]', { timeout: 20_000 });
}

/** Open the reusable UserMenu and click Sign Out for the given portal. */
export async function signOutPortal(page: Page, portal: "admin" | "customer"): Promise<void> {
  await page.getByTestId(`${portal}-user-menu-trigger`).click();
  await page.getByTestId(`${portal}-logout-btn`).click();
  if (portal === "customer") {
    // Customer sign-out returns to the public homepage, so the workspace gate is reopened.
    await openCustomerAuthGate(page);
    await page.getByTestId("customer-tab-login").click();
  } else {
    const adminSubmit = page.getByTestId("admin-modal-submit");
    const adminSignIn = page.getByTestId("admin-landing-signin-btn");
    await Promise.race([
      adminSubmit.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
      adminSignIn.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
    ]);
    if (!(await adminSubmit.isVisible().catch(() => false)) && (await adminSignIn.isVisible().catch(() => false))) {
      await adminSignIn.click();
    }
  }
  await expect(page.getByTestId(`${portal}-modal-submit`)).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("socion-brand-logo").first()).toBeVisible();
}

/** Register a brand-new Customer Portal account and land inside Workspace Dashboard. */
export async function openCustomerAuthGate(page: Page): Promise<void> {
  const authTab = page.getByTestId("customer-tab-register");
  const signInBtn = page
    .getByTestId("public-header-login-btn")
    .or(page.getByRole("button", { name: "Sign In to Workspace" }))
    .first();
  await Promise.race([
    authTab.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
    signInBtn.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
  ]);
  if (!(await authTab.isVisible().catch(() => false)) && (await signInBtn.isVisible().catch(() => false))) {
    await signInBtn.click();
  }
}

export async function registerCustomerPortalAccount(
  page: Page,
  opts: {
    email: string;
    password?: string;
    fullName?: string;
    orgName?: string;
    orgType?: "STANDARD" | "AGENCY";
  }
): Promise<void> {
  const password = opts.password ?? "CustomerPass123!";
  const fullName = opts.fullName ?? "Priya Sharma";
  const orgName = opts.orgName ?? `E2E Org ${Date.now()}`;

  await settlePortalPage(page);
  await page.goto(CUSTOMER_URL);
  await openCustomerAuthGate(page);
  await page.waitForSelector('[data-testid="customer-tab-register"]', { timeout: 20_000 });
  await page.click('[data-testid="customer-tab-register"]');
  await page.fill('[data-testid="customer-modal-fullname"]', fullName);
  const orgInput = page.locator('[data-testid="customer-auth-modal"] input[placeholder="Acme Growth Labs"]');
  if (await orgInput.isVisible().catch(() => false)) {
    await orgInput.fill(orgName);
  }
  if (opts.orgType && opts.orgType !== "STANDARD") {
    throw new Error(
      `Customer signup now creates STANDARD workspaces only (requested orgType=${opts.orgType}). Use the Partner Portal for AGENCY accounts.`,
    );
  }
  await page.fill('[data-testid="customer-modal-email"]', opts.email);
  await fillCredentialInput(page, '[data-testid="customer-modal-password"]', password);
  const checkboxes = page.locator('[data-testid="customer-auth-modal"] input[type="checkbox"]');
  const cbCount = await checkboxes.count();
  for (let i = 0; i < cbCount; i += 1) {
    if (!(await checkboxes.nth(i).isChecked())) {
      await checkboxes.nth(i).check();
    }
  }
  await completePortalCaptcha(page);
  await page.click('[data-testid="customer-modal-submit"]');
  await completeEmailOtpChallengeIfPrompted(page, opts.email, "customer");
  await page.waitForSelector('[data-testid="customer-user-menu-trigger"]', { timeout: 20_000 });
}

/**
 * Ensures at least one active public Subscription Plan & Coupon exist in PostgreSQL
 * so Customer Portal E2E runs remain 100% independent of Admin spec execution order.
 */
export async function ensurePublicPlanAndCoupon(
  request: APIRequestContext,
  adminCreds = BOOTSTRAP_ADMIN
): Promise<{ planCode: string; couponCode: string }> {
  const loginRes = await request.post(`${API_URL}/api/v1/auth/login`, {
    data: { email: adminCreds.email, password: adminCreds.password },
  });
  expect(loginRes.ok()).toBeTruthy();
  const loginJson = (await loginRes.json()) as {
    data: { access_token: string; default_organization_id: string };
  };
  const token = loginJson.data.access_token;
  const orgId = loginJson.data.default_organization_id;

  const stamp = Date.now();
  // The public catalogue deliberately hides plans whose code starts with "E2E_" or whose
  // name starts with "E2E ", so the plan the customer journey must actually see is
  // created under a different prefix.
  const planCode = `PW_CUST_${stamp}`;
  const couponCode = `CUST25_${stamp}`;

  await request.post(`${API_URL}/api/v1/integrations/providers/seed`, {
    headers: { Authorization: `Bearer ${token}`, "X-Organization-ID": orgId },
  });
  for (const [fKey, fName, fCat, fUnit] of [
    ["integration.connections.max", "External Platform Connections", "INTEGRATIONS", "connections"],
    ["integration.business_profiles.max", "Connected Business Profiles", "INTEGRATIONS", "profiles"],
    ["gbp.sync", "Google Business Profile Sync", "INTEGRATIONS", "sync_jobs"],
    ["gbp.reviews.reply", "Google Business Profile Review Replies", "REPUTATION", "replies"],
    ["gbp.posts.publish", "Google Business Profile Local Posts", "PUBLISHING", "posts"],
    ["ai.tokens.monthly", "AI Tokens Monthly Pool", "AI", "tokens"],
    ["ai.images.monthly", "AI Image Generation Monthly Limit", "AI", "images"],
    ["ai.videos.monthly", "AI Video Generation Monthly Limit", "AI", "videos"],
    ["ai.prompts.max", "Custom AI Prompt Templates", "AI", "templates"],
    ["ai.brand_voices.max", "AI Brand Voice Profiles", "AI", "profiles"],
    ["ai.library_items.max", "AI Content Library Draft Capacity", "AI", "items"],
    ["publishing.scheduled.max", "Active Scheduled Posts Quota", "PUBLISHING", "schedules"],
    ["publishing.posts.monthly", "Monthly Published Targets Quota", "PUBLISHING", "posts"],
    ["publishing.media.mb", "Publishing Media Storage Quota", "PUBLISHING", "mb"],
    ["approvals.workflows.max", "Active Approval Workflows", "APPROVALS", "workflows"],
    ["approvals.submissions.monthly", "Monthly Approval Submissions", "APPROVALS", "submissions"],
    ["approvals.multistage.enabled", "Multi-Stage & Parallel Approvals", "APPROVALS", "enabled"],
    ["approvals.delegation.enabled", "Approval Reviewer Delegation", "APPROVALS", "enabled"],
    ["approvals.bulk.enabled", "Guarded Bulk Approval Actions", "APPROVALS", "enabled"],
    ["approvals.audit_export.enabled", "Approval Audit CSV Export", "APPROVALS", "enabled"],
    ["campaigns.max", "Omnichannel Marketing Campaigns", "CAMPAIGNS", "campaigns"],
    ["campaigns.active.max", "Concurrent Active Marketing Campaigns", "CAMPAIGNS", "campaigns"],
    ["campaigns.budget_controls.enabled", "Campaign Budget Ledger & Spend Threshold Alerts", "CAMPAIGNS", "boolean"],
    ["campaigns.analytics.enabled", "Campaign Attribution & ROI Analytics", "CAMPAIGNS", "boolean"],
    ["campaigns.export.enabled", "Campaign CSV & JSON Report Export", "CAMPAIGNS", "boolean"],
    ["creative.projects.max", "Creative Studio Projects", "CREATIVE_STUDIO", "projects"],
    ["creative.templates.max", "Custom Design Templates", "CREATIVE_STUDIO", "templates"],
    ["creative.ai_edits.monthly", "AI Creative Image Edits Monthly", "CREATIVE_STUDIO", "edits"],
    ["creative.exports.monthly", "Creative Studio Monthly Exports", "CREATIVE_STUDIO", "exports"],
    ["brand.assets.max", "Brand Asset Library Items", "CREATIVE_STUDIO", "assets"],
    ["brand.storage.mb", "Brand Asset Storage Quota", "CREATIVE_STUDIO", "mb"],
  ]) {
    await request.post(`${API_URL}/api/v1/admin/feature-catalogue`, {
      headers: { Authorization: `Bearer ${token}`, "X-Organization-ID": orgId },
      data: { feature_key: fKey, name: fName, description: fName, category: fCat, default_unit: fUnit },
    });
  }

  const planRes = await request.post(`${API_URL}/api/v1/admin/plans`, {
    headers: {
      Authorization: `Bearer ${token}`,
      "X-Organization-ID": orgId,
      "Idempotency-Key": `pw-plan-${stamp}`,
    },
    data: {
      code: planCode,
      name: `Playwright Customer Growth ${stamp}`,
      description: "Playwright automated E2E commercial tier",
      plan_type: "STANDARD",
      billing_cycle: "MONTHLY",
      price: 99.0,
      currency: "USD",
      trial_days: 15,
      tier_level: 1,
      is_public: true,
      features: [
        {
          feature_key: "business.count",
          is_enabled: true,
          allowance: 5,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "branch.count",
          is_enabled: true,
          allowance: 15,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.copy.generate",
          is_enabled: true,
          allowance: 250,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "integration.connections.max",
          is_enabled: true,
          allowance: 10,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "integration.business_profiles.max",
          is_enabled: true,
          allowance: 10,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "gbp.sync",
          is_enabled: true,
          allowance: 500,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "gbp.reviews.reply",
          is_enabled: true,
          allowance: 250,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "gbp.posts.publish",
          is_enabled: true,
          allowance: 100,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.tokens.monthly",
          is_enabled: true,
          allowance: 100000,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.images.monthly",
          is_enabled: true,
          allowance: 50,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.videos.monthly",
          is_enabled: true,
          allowance: 5,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.prompts.max",
          is_enabled: true,
          allowance: 50,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.brand_voices.max",
          is_enabled: true,
          allowance: 25,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "ai.library_items.max",
          is_enabled: true,
          allowance: 500,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "publishing.scheduled.max",
          is_enabled: true,
          allowance: 100,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "publishing.posts.monthly",
          is_enabled: true,
          allowance: 500,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "publishing.media.mb",
          is_enabled: true,
          allowance: 5120,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.workflows.max",
          is_enabled: true,
          allowance: 20,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.submissions.monthly",
          is_enabled: true,
          allowance: 500,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.multistage.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.delegation.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.bulk.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "approvals.audit_export.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "campaigns.max",
          is_enabled: true,
          allowance: 50,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "campaigns.active.max",
          is_enabled: true,
          allowance: 25,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "campaigns.budget_controls.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "campaigns.analytics.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "campaigns.export.enabled",
          is_enabled: true,
          allowance: 1,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "creative.projects.max",
          is_enabled: true,
          allowance: 50,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "creative.templates.max",
          is_enabled: true,
          allowance: 100,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "creative.ai_edits.monthly",
          is_enabled: true,
          allowance: 200,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "creative.exports.monthly",
          is_enabled: true,
          allowance: 250,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "brand.assets.max",
          is_enabled: true,
          allowance: 500,
          period: "MONTHLY",
          is_unlimited: false,
        },
        {
          feature_key: "brand.storage.mb",
          is_enabled: true,
          allowance: 2048,
          period: "MONTHLY",
          is_unlimited: false,
        },
      ],
      limits: { max_users: 10 },
      metadata: { source: "playwright-e2e" },
    },
  });
  expect(planRes.ok()).toBeTruthy();

  const couponRes = await request.post(`${API_URL}/api/v1/admin/coupons`, {
    headers: {
      Authorization: `Bearer ${token}`,
      "X-Organization-ID": orgId,
    },
    data: {
      code: couponCode,
      discount_type: "PERCENTAGE",
      discount_value: 25,
      currency: "USD",
      max_redemptions: 100,
    },
  });
  expect(couponRes.ok()).toBeTruthy();

  return { planCode, couponCode };
}

export const sensitivePortalOptions = {
  trace: "off",
  video: "off",
  screenshot: "off",
  serviceWorkers: "block",
} as const;

export const test = base.extend<{ realApi: PortalRuntime }>({
  realApi: [async ({ context, page }, use) => {
    const runtime = await observeRealApi(context, page);
    await use(runtime);
    await runtime.idle();
    runtime.assertHealthy();
  }, { auto: true }],
});
