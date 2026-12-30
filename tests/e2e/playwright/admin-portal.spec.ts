/**
 * E2E: Admin Portal — SocionAI Platform Administration Console (http://localhost:3000)
 *
 * Full Coverage Across All Admin Modules:
 *  1. Brand Identity & ThemeToggle: primary light logo swaps cleanly to knockout white logo on dark mode
 *  2. Platform Admin Authentication: bootstrap awareness & sign in
 *  3. Health & Celery Jobs Panel: PostgreSQL 16, Redis 7.2, Silo S3 readiness badges + live Celery task dispatch -> SUCCESS
 *  4. Plans & Coupons Panel: Feature Catalogue registration, Subscription Plan creation + toggle active, Promo Coupon creation
 *  5. Taxonomy & Businesses Panel: Seed platform categories & industries and verify rendering
 *  6. Organizations Panel: Multi-tenant directory, Audit Logs drawer, Suspend & Reinstate lifecycle
 *  7. Sign Out & Session Clear: returns cleanly to Auth Gate with zero console/page errors
 */
import {
  expect,
  test,
  ADMIN_URL,
  API_URL,
  adminLogin,
  attachRuntimeErrorGuard,
  BOOTSTRAP_ADMIN,
  saveEvidenceScreenshot,
  sensitivePortalOptions,
  clickPortalNav,
  visibleTestId,
} from "./fixtures";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

test.describe("Admin Portal — Complete Platform Governance E2E", () => {
  test("1. Brand identity, light/dark knockout logo switch, and sign-in gate", async ({ page }) => {
    const errors = attachRuntimeErrorGuard(page);

    await page.goto(ADMIN_URL);
    await page.waitForSelector('[data-testid="admin-tab-login"]', { timeout: 45_000 });
    await expect(page.getByTestId("environment-banner")).toBeVisible();

    const logo = page.getByTestId("public-site-header").getByTestId("socion-brand-logo");
    await expect(logo).toBeVisible();
    await expect(logo).toHaveAttribute("data-logo-variant", "light-primary");
    await expect(logo).toContainText("SocionAI");

    await saveEvidenceScreenshot(page, "01-admin-auth-light.png");

    // Toggle dark mode -> must apply `.dark` on <html> AND switch BrandLogo to knockout white
    const toggle = page.getByTestId("theme-toggle").first();
    await toggle.click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await expect(logo).toHaveAttribute("data-logo-variant", "dark-knockout");
    await expect(logo).toContainText("SocionAI");

    await saveEvidenceScreenshot(page, "02-admin-auth-dark.png");

    // Toggle back to light mode
    await toggle.click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    expect(errors).toEqual([]);
  });

  test("2. Full Admin Console lifecycle (Health, Celery, Plans, Coupons, Features, Taxonomy, Orgs, Sign Out)", async ({
    page,
    request,
  }) => {
    test.setTimeout(150_000);
    const errors = attachRuntimeErrorGuard(page);
    const stamp = Date.now();

    // Ensure a disposable tenant org exists for safe suspend/reinstate verification
    const disposableOrgName = `E2E Disposable Org ${stamp}`;
    const regDisposable = await request.post(`${API_URL}/api/v1/auth/register`, {
      data: {
        email: `disp-${stamp}@tenant.example.com`,
        password: "TenantPass123!",
        full_name: "Disposable Org Owner",
        organization_name: disposableOrgName,
        org_type: "STANDARD",
      },
    });
    expect(regDisposable.ok()).toBeTruthy();
    const dispData = (await regDisposable.json()) as {
      data: { default_organization_id: string };
    };
    const disposableOrgId = dispData.data.default_organization_id;

    // Sign in as Platform Admin
    await adminLogin(page, BOOTSTRAP_ADMIN);
    await expect(page.getByTestId("admin-user-menu-trigger")).toHaveAttribute(
      "aria-label",
      `Account menu for ${BOOTSTRAP_ADMIN.email}`,
    );
    await expect(page.getByTestId("environment-banner")).toBeVisible();

    // ── Default Tab 0: Platform Overview Control Center ──────────────────────
    await expect(page.getByTestId("admin-platform-overview-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-overview-env-DEV")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-overview-env-QA")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-overview-env-PROD")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "02b-admin-platform-overview.png");

    // ── Tab 1: Health & Celery Jobs ──────────────────────────────────────────
    await clickPortalNav(page, "admin-nav", "health");
    await expect(page.locator("text=PostgreSQL 16 + pgvector")).toBeVisible();
    await expect(page.locator("text=PostgreSQL 16 connection responsive")).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.locator("text=Redis 7.2 responsive")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("text=Silo/MinIO S3 object storage responsive")).toBeVisible({
      timeout: 15_000,
    });

    await page.fill('[data-testid="sample-job-name-input"]', `pw_celery_probe_${stamp}`);
    await page.click('[data-testid="trigger-sample-job-btn"]');
    const jobResult = page.getByTestId("sample-job-result");
    await expect(jobResult).toBeVisible({ timeout: 25_000 });
    await expect(page.getByTestId("sample-job-status")).toContainText("SUCCESS", {
      timeout: 25_000,
    });
    await saveEvidenceScreenshot(page, "03-admin-health-celery.png");

    // ── Tab 2: Plans, Coupons & Feature Catalogue ────────────────────────────
    await clickPortalNav(page, "admin-nav", "billing");

    const planCode = `E2E_PLAN_${stamp}`;
    await page.fill('[data-testid="plan-code-input"]', planCode);
    await page.fill('[data-testid="plan-name-input"]', `E2E Growth ${stamp}`);
    await page.fill('[data-testid="plan-price-input"]', "129.00");
    await page.click('[data-testid="create-plan-submit"]');

    await expect(page.getByTestId("admin-billing-feedback")).toContainText(planCode, {
      timeout: 15_000,
    });
    // The shared DEV catalogue keeps every plan created by earlier runs, so the new plan is
    // filtered for rather than assumed to sit on the first page.
    await page.fill('[data-testid="admin-plans-search"]', planCode);
    await expect(page.getByTestId("admin-plans-table")).toContainText(planCode);

    const couponCode = `PW25_${stamp}`;
    await page.fill('[data-testid="coupon-code-input"]', couponCode);
    await page.fill('[data-testid="coupon-value-input"]', "25");
    await page.click('[data-testid="create-coupon-submit"]');
    await expect(page.getByTestId("admin-coupons-list")).toContainText(couponCode, {
      timeout: 15_000,
    });

    // Register a feature catalogue item
    const featureKey = `pw.feature.${stamp}`;
    await page.fill('input[placeholder="feature.key"]', featureKey);
    await page.fill('input[placeholder="Display name"]', "Playwright AI Quota");
    await page.click('button:has-text("Add")');
    await expect(page.locator(".font-mono", { hasText: featureKey })).toBeVisible({ timeout: 15_000 });

    await saveEvidenceScreenshot(page, "04-admin-billing-plans.png");

    // ── Tab 3: Taxonomy & Businesses ─────────────────────────────────────────
    await clickPortalNav(page, "admin-nav", "taxonomy");
    await expect(page.getByTestId("seed-taxonomy-btn")).toBeVisible({ timeout: 10_000 });
    await page.click('[data-testid="seed-taxonomy-btn"]');
    await expect(page.getByTestId("taxonomy-seed-feedback")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("taxonomy-categories-list").locator("span").first()).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByTestId("taxonomy-industries-list").locator("span").first()).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "05-admin-taxonomy.png");

    // ── Tab 4: Organizations Governance & Audit Trail ────────────────────────
    await clickPortalNav(page, "admin-nav", "organizations");
    // The shared DEV directory accumulates organizations, so the freshly registered one is
    // filtered for instead of relying on it landing on the first page.
    await page.fill('[data-testid="admin-orgs-search"]', disposableOrgName);
    const orgRow = page.getByTestId(`admin-org-row-${disposableOrgId}`);
    await expect(orgRow).toBeVisible({ timeout: 15_000 });
    await expect(orgRow).toContainText(disposableOrgName);

    // Suspend -> verify SUSPENDED badge -> Reinstate -> verify ACTIVE badge
    await visibleTestId(page, `toggle-suspend-${disposableOrgId}`).click();
    await expect(orgRow).toContainText("SUSPENDED", { timeout: 15_000 });
    await visibleTestId(page, `toggle-suspend-${disposableOrgId}`).click();
    await expect(orgRow).toContainText("ACTIVE", { timeout: 15_000 });

    // Open Audit Logs for that organization
    await visibleTestId(page, `inspect-audit-${disposableOrgId}`).click();
    const auditList = page.getByTestId("admin-audit-log-list");
    await expect(auditList).toBeVisible({ timeout: 15_000 });
    await expect(auditList).toContainText("organization:suspended", { timeout: 10_000 });
    await expect(auditList).toContainText("organization:reinstated", { timeout: 10_000 });
    await saveEvidenceScreenshot(page, "06-admin-organizations-audit.png");

    // ── Tab 5: Platform AI Governance & Capabilities ─────────────────────────
    await clickPortalNav(page, "admin-nav", "ai_governance");
    await expect(page.getByTestId("admin-ai-governance-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-ai-provider-gemini")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-ai-models-table")).toContainText("Gemini 2.5 Pro", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "06b-admin-ai-governance.png");

    // ── Tab 6: Releases, Change Impact & Approval Governance ──────────────────
    await clickPortalNav(page, "admin-nav", "releases");
    await expect(page.getByTestId("admin-release-governance-panel")).toBeVisible({ timeout: 15_000 });
    const pwRelTag = `v1.31.98-pw-${stamp}`;
    await page.fill('input[placeholder="Release tag"]', pwRelTag);
    await page.fill('input[placeholder="Commit SHA"]', `pw${stamp}`);
    await page.click('[data-testid="create-release-submit"]');
    await expect(page.getByTestId("release-gov-feedback")).toContainText(pwRelTag, {
      timeout: 15_000,
    });
    await expect(page.getByTestId(`release-row-${pwRelTag}`)).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "06c-admin-releases-governance.png");

    // ── Tab 7: Ops Monitoring, Test Gates & User Directory ──────────────────
    await clickPortalNav(page, "admin-nav", "ops");
    await expect(page.getByTestId("admin-ops-telemetry-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("admin-ops-telemetry-panel")).toContainText("PostgreSQL 16", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "06d-admin-ops-telemetry.png");

    await page
      .getByTestId("admin-ops-telemetry-panel")
      .getByRole("button", { name: "Users, Roles & Integrations" })
      .click();
    await expect(page.getByTestId("admin-ops-telemetry-panel")).toContainText("Google Business Profile", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "06e-admin-ops-users-integrations.png");

    await page
      .getByTestId("admin-ops-telemetry-panel")
      .getByRole("button", { name: "Feature Flags & Support" })
      .click();
    await expect(page.getByTestId("admin-ops-telemetry-panel")).toContainText(
      "Tenant Support & Diagnostic Cases",
      { timeout: 15_000 }
    );
    const firstFlagToggle = page
      .getByTestId("admin-ops-telemetry-panel")
      .getByRole("button", { name: "Toggle" })
      .first();
    if (await firstFlagToggle.isVisible()) {
      await firstFlagToggle.click();
      await expect(page.getByTestId("admin-ops-telemetry-panel")).toContainText("Updated flag", {
        timeout: 10_000,
      });
      await firstFlagToggle.click();
    }
    await saveEvidenceScreenshot(page, "06f-admin-ops-flags-support.png");

    await page
      .getByTestId("admin-ops-telemetry-panel")
      .getByRole("button", { name: "Tests & Live Monitoring" })
      .click();

    // Responsive: phone footer holds every admin section; desktop docks the same nav under the header.
    await page.setViewportSize({ width: 390, height: 844 });
    const mobileNav = page.getByTestId("app-shell-nav");
    await expect(mobileNav).toBeVisible();
    await expect(page.getByTestId("admin-nav-mobile-overview")).toBeVisible();
    await expect(page.getByTestId("admin-nav-more")).toBeVisible();
    await page.getByTestId("admin-nav-more").click();
    const collapsedMoreGroups = page.locator('[data-testid^="admin-nav-more-group-"][aria-expanded="false"]');
    while ((await collapsedMoreGroups.count()) > 0 && !(await page.getByTestId("admin-nav-more-item-taxonomy").isVisible())) {
      await collapsedMoreGroups.first().click();
    }
    await expect(page.getByTestId("admin-nav-more-item-taxonomy")).toBeVisible();
    await page.getByTestId("admin-nav-more-close").click();
    const mobilePosition = await mobileNav.evaluate((el) => getComputedStyle(el).position);
    expect(mobilePosition).toBe("fixed");
    await page.setViewportSize({ width: 1280, height: 800 });
    const desktopPosition = await mobileNav.evaluate((el) => getComputedStyle(el).position);
    expect(desktopPosition).toBe("static");

    // ── Sign Out ─────────────────────────────────────────────────────────────
    await page.click('[data-testid="admin-user-menu-trigger"]');
    await page.click('[data-testid="admin-logout-btn"]');
    await expect(page.getByTestId("admin-tab-login")).toBeVisible({ timeout: 10_000 });

    expect(errors).toEqual([]);
  });
});
