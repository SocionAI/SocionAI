import { expect, test, type Page, type Route } from "@playwright/test";

const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://localhost:3000";
const PARTNER_URL = process.env.PARTNER_URL ?? "http://localhost:3001";
const ADMIN_URL = process.env.ADMIN_URL ?? "http://localhost:3002";
const publicPlanRoutes = new WeakMap<Page, (route: Route) => Promise<void>>();

function attachRuntimeErrorGuard(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    const text = msg.text();
    const loc = msg.location().url;
    const expectedAnonAuth =
      (text.includes("401") || text.includes("Unauthorized")) &&
      /\/api\/v1\/auth\/(me|refresh)$/.test(loc);
    if (!expectedAnonAuth) errors.push(`console.error: ${text} (${loc})`);
  });
  return errors;
}

async function mockAnonymousPublicApi(
  page: Page,
  footerConfiguration?: Record<string, unknown>,
): Promise<void> {
  publicPlanRoutes.set(page, async (route) => {
    const origin = route.request().headers().origin;
    await route.fulfill({
      status: 200,
      headers: {
        "Access-Control-Allow-Origin": origin ?? "*",
        "Access-Control-Allow-Credentials": "true",
      },
      json: { success: true, data: [], meta: null },
    });
  });
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const origin = request.headers().origin;
    const headers = {
      "Access-Control-Allow-Origin": origin ?? "*",
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers":
        request.headers()["access-control-request-headers"] ?? "content-type",
    };
    if (request.method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }

    const pathname = new URL(request.url()).pathname;
    if (pathname === "/api/v1/auth/me" || pathname === "/api/v1/auth/refresh") {
      await route.fulfill({
        status: 401,
        headers,
        json: { success: false, error: { code: "UNAUTHENTICATED" } },
      });
      return;
    }
    if (pathname === "/api/v1/public/bootstrap") {
      await route.fulfill({
        status: 200,
        headers,
        json: {
          success: true,
          data: footerConfiguration
            ? {
                product_name: "SocionAI",
                navigation_schema: { footer: footerConfiguration },
              }
            : {},
          meta: null,
        },
      });
      return;
    }
    if (pathname === "/api/v1/platform/status") {
      await route.fulfill({
        status: 200,
        headers,
        json: {
          success: true,
          data: {
            overall_status: "PENDING",
            generated_at: "2026-12-31T00:00:00Z",
            services: [],
            active_incidents: [],
            resolved_incidents: [],
            scheduled_maintenance: [],
          },
          meta: null,
        },
      });
      return;
    }
    if (pathname === "/api/v1/platform/environment") {
      await route.fulfill({
        status: 200,
        headers,
        json: {
          success: true,
          data: {
            environment: "DEV",
            environment_tier: "DEV",
            app_name: "SocionAI",
            app_version: "test",
            commit_sha: "test",
            release_channel: "local",
            sandbox_mode: true,
            debug_mode: true,
            feature_flags: {},
            banner: { banner_enabled: false },
          },
          meta: null,
        },
      });
      return;
    }
    if (pathname === "/api/v1/plans") {
      await publicPlanRoutes.get(page)?.(route);
      return;
    }
    if (pathname === "/api/v1/health/ready") {
      await route.fulfill({
        status: 200,
        headers,
        json: { success: true, data: { status: "healthy" }, meta: null },
      });
      return;
    }
    if (pathname === "/api/v1/auth/captcha/challenge") {
      await route.fulfill({
        status: 200,
        headers,
        json: {
          success: true,
          data: {
            challenge_id: "e2e-captcha-challenge",
            svg: '<svg xmlns="http://www.w3.org/2000/svg" width="180" height="56"><rect width="100%" height="100%" fill="#f4f8f7"/><text x="12" y="38" font-family="sans-serif" font-size="24" letter-spacing="4">ABC123</text></svg>',
            prompt: "Enter the 6 characters shown in the image",
            token: "e2e-captcha-token",
            expires_in_seconds: 300,
          },
          meta: null,
        },
      });
      return;
    }
    await route.fulfill({
      status: 404,
      headers,
      json: { success: false, error: { code: "NOT_FOUND" } },
    });
  });
}

async function settlePortalPage(page: Page): Promise<void> {
  await page
    .waitForLoadState("networkidle", { timeout: 10_000 })
    .catch(() => null);
  await page.waitForTimeout(250);
}

/**
 * SHR-WEB-001 — Shared Layout Chrome live E2E verification.
 * Verifies brand logo unification, teal theme tokens, dynamic copyright,
 * dark-mode surface tokens, public header/footer menus, and authenticated
 * AppShell collapse toggle, compact footer, command palette focus/keyboard nav,
 * and mobile More sheet accessibility utilities across Customer, Partner & Admin.
 */
test.describe("SHR-WEB-001 Shared Layout Chrome", () => {
  test.beforeEach(async ({ page }) => {
    await mockAnonymousPublicApi(page);
  });

  test("customer public pages render unified BrandLogo, teal tokens, dynamic copyright, and clean console", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    // Unified BrandLogo rendered in header + footer (no blank hydration flash / no duplicate raw SVG)
    const logos = page.getByTestId("socion-brand-logo");
    await expect(logos.first()).toBeVisible();
    expect(await logos.count()).toBeGreaterThanOrEqual(2);
    const loginAction = page.getByRole("button", { name: /Login/ });
    await expect(loginAction.locator("svg")).toHaveCount(1);
    const publicNav = page.getByRole("navigation", {
      name: "Public Navigation",
    });
    expect(await publicNav.locator("img, svg").count()).toBeGreaterThan(0);
    const dropdown = publicNav.locator("button").first();
    await dropdown.click();
    const submenu = page.getByTestId("public-header-dropdown-panel-platform");
    await expect(submenu).toBeVisible();
    expect(await submenu.locator("a img, a svg").count()).toBeGreaterThan(0);

    // Dynamic copyright year with proper punctuation (replaces static © 2026 without period)
    const footer = page.locator("footer").first();
    await footer.scrollIntoViewIfNeeded();
    expect(await footer.locator("nav a img, nav a svg").count()).toBeGreaterThan(0);
    const year = String(new Date().getFullYear());
    await expect(footer).toContainText(
      `© ${year} SocionAI. All rights reserved.`,
    );

    // theme.css aligned to teal primary (no legacy indigo #4f46e5 / #6366f1)
    const primaryLight = await page.evaluate(() =>
      getComputedStyle(document.documentElement)
        .getPropertyValue("--socion-primary")
        .trim()
        .toLowerCase(),
    );
    expect(primaryLight).not.toBe("#4f46e5");
    expect(primaryLight).not.toBe("#6366f1");

    // Toggle dark theme and confirm dark surface token updates without legacy indigo
    const themeToggle = page.getByTestId("theme-toggle").first();
    await themeToggle.click();
    await page.waitForTimeout(150);
    const themeState = await page.evaluate(() => ({
      isDark: document.documentElement.classList.contains("dark"),
      primaryDark: getComputedStyle(document.documentElement)
        .getPropertyValue("--socion-primary")
        .trim()
        .toLowerCase(),
    }));
    expect(themeState.isDark).toBe(true);
    expect(themeState.primaryDark).not.toBe("#6366f1");

    // Reset back to light theme for subsequent assertions
    await themeToggle.click();
    expect(errors).toEqual([]);
    await loginAction.click();
    await expect(page.getByTestId("customer-modal-submit")).toBeVisible();
  });

  test("partner and admin public entry pages load cleanly with shared header, ThemeToggle, and BrandLogo", async ({
    page,
  }) => {
    for (const [label, url] of [
      ["partner", PARTNER_URL],
      ["admin", ADMIN_URL],
    ] as const) {
      const errors = attachRuntimeErrorGuard(page);
      await page.setViewportSize({ width: 1280, height: 800 });
      const res = await page.goto(url, { waitUntil: "domcontentloaded" });
      expect(res?.status() ?? 0, `${label} HTTP status`).toBeLessThan(500);
      await settlePortalPage(page);

      await expect(page.getByTestId("socion-brand-logo").first()).toBeVisible();
      await expect(page.getByTestId("theme-toggle").first()).toBeVisible();

      const primary = await page.evaluate(() =>
        getComputedStyle(document.documentElement)
          .getPropertyValue("--socion-primary")
          .trim()
          .toLowerCase(),
      );
      expect(
        primary,
        `${label} primary token must not be legacy indigo`,
      ).not.toBe("#4f46e5");
      expect(errors, `${label} console/page errors`).toEqual([]);
    }
  });

  test("mobile public header menu and footer accordions work cleanly on portrait viewport", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth + 1,
    );
    expect(overflow, "no horizontal overflow at 390x844").toBe(true);

    const mobileToggle = page.getByTestId("public-mobile-menu-toggle");
    await expect(mobileToggle).toBeVisible();
    await mobileToggle.click();
    await expect(page.locator("#public-header-mobile-nav")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator("#public-header-mobile-nav")).toBeHidden();

    // Footer menus are expanded and visible immediately on mobile, and remain toggleable
    const footer = page.locator("footer").first();
    await footer.scrollIntoViewIfNeeded();
    await expect(footer.getByRole("link", { name: "Features" })).toBeVisible();
    await expect(footer.getByRole("link", { name: "Privacy Policy" })).toBeVisible();
    const productToggle = footer.getByRole("button", { name: "Product" });
    if (await productToggle.isVisible()) {
      await expect(productToggle).toHaveAttribute("aria-expanded", "true");
      await productToggle.click();
      await expect(productToggle).toHaveAttribute("aria-expanded", "false");
      await productToggle.click();
      await expect(productToggle).toHaveAttribute("aria-expanded", "true");
    }

    expect(errors).toEqual([]);
  });

  test("public header disclosures and contextual icons work on desktop and mobile", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    await mockAnonymousPublicApi(page);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    const platformTrigger = page.getByTestId(
      "public-header-dropdown-trigger-platform",
    );
    await expect(platformTrigger.locator("img")).toHaveCount(1);
    await platformTrigger.click();
    const platformPanel = page.getByTestId(
      "public-header-dropdown-panel-platform",
    );
    await expect(platformPanel).toBeVisible();
    await expect(platformPanel.getByRole("link")).toHaveCount(3);
    const submenuIcons = await platformPanel.locator("a img").evaluateAll(
      (images) => images.map((image) => (image as HTMLImageElement).src),
    );
    expect(new Set(submenuIcons).size).toBeGreaterThan(1);
    await page.keyboard.press("Escape");
    await expect(platformPanel).toBeHidden();

    const footer = page.locator("footer").first();
    const featureLink = footer.getByRole("link", { name: "Features" });
    const pricingLink = footer.getByRole("link", { name: "Pricing" });
    await expect(featureLink.locator("img")).toHaveCount(1);
    await expect(pricingLink.locator("img")).toHaveCount(1);
    const featureIcon = await featureLink.locator("img").getAttribute("src");
    const pricingIcon = await pricingLink.locator("img").getAttribute("src");
    expect(featureIcon).not.toBe(pricingIcon);

    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByTestId("public-mobile-menu-toggle").click();
    const mobileNav = page.getByRole("navigation", {
      name: "Mobile navigation",
    });
    await expect(mobileNav).toBeVisible();
    const mobileTrigger = page.getByTestId(
      "public-header-mobile-dropdown-trigger-platform",
    );
    await mobileTrigger.click();
    const mobilePanel = page.getByTestId(
      "public-header-mobile-dropdown-panel-platform",
    );
    await expect(mobilePanel).toBeVisible();
    await expect(mobilePanel.getByRole("link")).toHaveCount(3);
    await page.keyboard.press("Escape");
    await expect(mobileNav).toBeHidden();
    expect(errors).toEqual([]);
  });

  test("public header and footer destinations resolve across all portals", async ({
    page,
  }) => {
    test.setTimeout(180_000);
    const portalUrls = [CUSTOMER_URL, PARTNER_URL, ADMIN_URL];
    const portalOrigins = new Set(
      portalUrls.map((url) => new URL(url).origin),
    );

    for (const portalUrl of portalUrls) {
      const routePage = await page.context().newPage();
      const errors = attachRuntimeErrorGuard(routePage);
      await mockAnonymousPublicApi(routePage);
      await routePage.setViewportSize({ width: 1280, height: 800 });
      await routePage.goto(portalUrl, { waitUntil: "domcontentloaded" });
      await settlePortalPage(routePage);

      const publicLinkUrls = await routePage
        .locator("header a[href], footer a[href]")
        .evaluateAll((links) =>
          links.map((link) => (link as HTMLAnchorElement).href),
        );
      const destinations = new Set<string>();
      for (const linkUrl of publicLinkUrls) {
        const destination = new URL(linkUrl);
        if (portalOrigins.has(destination.origin)) {
          destinations.add(destination.toString());
        }
      }

      for (const destination of destinations) {
        const response = await routePage.goto(destination, {
          waitUntil: "domcontentloaded",
        });
        expect(
          response?.status() ?? 0,
          `${portalUrl} navigation destination ${destination}`,
        ).toBeLessThan(400);
        await settlePortalPage(routePage);
      }

      expect(errors).toEqual([]);
      await routePage.close();
    }
  });

  test("public header and footer avoid horizontal overflow across phone, tablet, and desktop layouts", async ({
    page,
  }) => {
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    for (const viewport of [
      { width: 390, height: 844 },
      { width: 844, height: 390 },
      { width: 768, height: 1024 },
      { width: 1024, height: 768 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(viewport);
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      );
      expect(hasOverflow, `horizontal overflow at ${viewport.width}x${viewport.height}`).toBe(false);
      await expect(page.getByTestId("public-site-header")).toBeVisible();
      await expect(page.locator("footer").first()).toBeVisible();
    }
  });

  test("customer mobile preview tabs are keyboard accessible and sample-only", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    await page.locator("#mobile-apps").scrollIntoViewIfNeeded();
    const homeTab = page.getByRole("tab", { name: "Home" });
    await expect(homeTab).toHaveAttribute("aria-selected", "true");
    await homeTab.focus();
    await page.keyboard.press("ArrowRight");
    await expect(
      page.getByRole("tab", { name: "Studio", exact: true }),
    ).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("tabpanel")).toContainText("Sample studio");
  });

  test("pricing catalog loading, billing display toggle, empty, and error states remain truthful", async ({
    page,
  }) => {
    const planResponse = {
      success: true,
      data: [
        {
          id: "seed-growth-starter",
          code: "STARTER_MONTHLY",
          name: "Growth Starter",
          description: "Multi-location brand & AI copy starter tier",
          price: "79.00",
          currency: "USD",
          billing_cycle: "MONTHLY",
          trial_days: 14,
        },
      ],
      meta: null,
    };
    let releasePlans: (() => void) | undefined;
    let catalogMode: "delayed" | "empty" | "error" = "delayed";
    publicPlanRoutes.set(page, async (route) => {
      const origin = route.request().headers().origin;
      const headers = {
        "Access-Control-Allow-Origin": origin ?? "*",
        "Access-Control-Allow-Credentials": "true",
      };
      if (catalogMode === "delayed") {
        await new Promise<void>((resolve) => {
          releasePlans = resolve;
        });
        await route.fulfill({ status: 200, headers, json: planResponse });
      } else if (catalogMode === "empty") {
        await route.fulfill({
          status: 200,
          headers,
          json: { success: true, data: [], meta: null },
        });
      } else {
        await route.fulfill({
          status: 503,
          headers,
          json: { success: false, error: { message: "Catalog unavailable" } },
        });
      }
    });

    await page.goto(`${CUSTOMER_URL}/pricing`, { waitUntil: "domcontentloaded" });
    await expect(page.getByTestId("pricing-loading-skeleton")).toBeVisible();
    await expect.poll(() => releasePlans).toBeDefined();
    releasePlans?.();
    await expect(page.getByRole("heading", { name: "Growth Starter" })).toBeVisible();
    await expect(page.getByTestId("pricing-cycle-monthly")).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await page.getByTestId("pricing-cycle-yearly").click();
    await expect(page.getByTestId("pricing-cycle-yearly")).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(page.getByText(/12-month cost projection: \$948\/yr/)).toBeVisible();

    catalogMode = "empty";
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(
      page.getByText("No public plans published", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Growth Starter")).toHaveCount(0);

    catalogMode = "error";
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(
      page.getByText("We could not reach the subscription catalog right now. Please retry."),
    ).toBeVisible();
  });

  test("newsletter unsubscribe requires an explicit click and sends portal scope without the URL token", async ({
    page,
  }) => {
    const token = "x".repeat(64);
    let submitted: { token?: string; portal_scope?: string } | undefined;
    let requestUrl = "";
    await page.route(
      "**/api/v1/public/newsletter/unsubscribe",
      async (route) => {
        submitted = route.request().postDataJSON() as {
          token?: string;
          portal_scope?: string;
        };
        requestUrl = route.request().url();
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            success: true,
            data: { unsubscribed: true },
            meta: null,
          }),
        });
      },
    );

    for (const [portalScope, portalUrl] of [
      ["customer", CUSTOMER_URL],
      ["partner", PARTNER_URL],
      ["admin", ADMIN_URL],
    ] as const) {
      await page.goto(`${portalUrl}/newsletter/unsubscribe#token=${token}`, {
        waitUntil: "domcontentloaded",
      });
      await expect(page).toHaveURL(
        new RegExp(`${new URL(portalUrl).host}/newsletter/unsubscribe`),
      );
      await expect(
        page.getByRole("button", { name: "Unsubscribe" }),
      ).toBeVisible();
      await expect.poll(() => submitted).toBeUndefined();
      await page.getByRole("button", { name: "Unsubscribe" }).click();
      await expect(page.getByRole("status")).toContainText(
        "You have been unsubscribed.",
      );
      expect(submitted).toEqual({ token, portal_scope: portalScope });
      expect(requestUrl).not.toContain(token);
      submitted = undefined;
    }
  });

  test("footer newsletter validates email, requires consent, shows spinner, and handles duplicate subscriptions", async ({
    page,
  }) => {
    const submittedEmails: string[] = [];
    let releaseSubscribe: (() => void) | undefined;
    await page.route("**/api/v1/public/branding/bootstrap", async (route) => {
      await route.fulfill({
        status: 200,
        json: {
          success: true,
          data: {
            product_name: "SocionAI",
            short_name: "Socion",
            tagline: "UI Fixture",
            palette_tokens: {},
            navigation_schema: {},
            is_white_labeled: false,
          },
          meta: null,
        },
      });
    });
    await page.route("**/api/v1/public/newsletter/subscribe", async (route) => {
      const body = route.request().postDataJSON() as { email?: string };
      if (body.email) submittedEmails.push(body.email);
      await new Promise<void>((resolve) => {
        releaseSubscribe = resolve;
      });
      await route.fulfill({
        status: 200,
        json: {
          success: true,
          data: {
            subscribed: true,
            status: "accepted",
            message:
              "If this email address is eligible, your subscription is active. Check your inbox for confirmation and unsubscribe details.",
          },
          meta: null,
        },
      });
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    const footer = page.locator("footer").first();
    const emailInput = footer.locator("#footer-newsletter-email");
    const submitBtn = footer.getByTestId("footer-newsletter-submit");
    const consentCheckbox = footer.locator('input[type="checkbox"]');

    // Invalid email error
    await emailInput.fill("not-an-email");
    await consentCheckbox.check();
    await submitBtn.click();
    await expect(footer.getByTestId("footer-newsletter-error")).toContainText(
      "valid email",
    );

    // Valid subscription shows circular spinner while pending
    await emailInput.fill("qa-reader@example.com");
    await submitBtn.click();
    await expect.poll(() => releaseSubscribe).toBeDefined();
    await expect(submitBtn).toHaveAttribute("aria-busy", "true");
    await expect(submitBtn.locator('[role="status"].animate-spin')).toHaveCount(1);
    releaseSubscribe?.();
    await expect(footer.getByTestId("footer-newsletter-status")).toContainText(
      "subscription is active",
    );

    // Duplicate subscription handled gracefully without error
    releaseSubscribe = undefined;
    await emailInput.fill("qa-reader@example.com");
    await submitBtn.click();
    await expect.poll(() => releaseSubscribe).toBeDefined();
    releaseSubscribe?.();
    await expect(footer.getByTestId("footer-newsletter-status")).toContainText(
      "subscription is active",
    );
    expect(submittedEmails).toEqual([
      "qa-reader@example.com",
      "qa-reader@example.com",
    ]);
  });

  test("authenticated admin AppShell verifies sidebar collapse, sticky layout, dark surface token, Ctrl+K palette focus, compact footer, and mobile More sheet", async ({
    page,
  }) => {
    // Explicit UI session fixture matching theme-persistence.spec.ts pattern:
    // verifies the real production Admin bundle AppShell chrome in Chromium
    // without solving or bypassing the live login CAPTCHA.
    const adminOrigin = new URL(ADMIN_URL).origin;
    let savedNavigationSchema: Record<string, unknown> = {};
    let publishedFooterConfiguration: Record<string, unknown> | undefined;
    const newsletterScopes: string[] = [];
    let releaseDraftSave: (() => void) | undefined;
    let releasePublish: (() => void) | undefined;
    const draftBrand = {
      id: "ui-fixture-brand",
      version: 1,
      status: "DRAFT",
      product_name: "SocionAI",
      short_name: "Socion",
      tagline: "UI Fixture",
      description: "Brand Studio test fixture",
      support_email: "help@example.test",
      palette_tokens: {},
      typography_tokens: {},
      component_styles: {},
      navigation_schema: {},
      third_party_licenses: [],
    };
    await page.route("**/api/v1/**", async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const headers = {
        "Access-Control-Allow-Origin": adminOrigin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers":
          route.request().headers()["access-control-request-headers"] ??
          "content-type",
      };
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers });
        return;
      }
      if (url.pathname === "/api/v1/auth/me") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              user: {
                id: "ui-fixture-admin",
                email: "fixture-admin@local.test",
                full_name: "Fixture Admin",
                is_platform_admin: true,
                platform_role: "SUPER_ADMIN",
                is_active: true,
                is_verified: true,
              },
              organizations: [],
              default_organization_id: null,
              access_token: "ui-fixture-token",
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/environment") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              environment: "development",
              environment_tier: "DEV",
              app_name: "SocionAI",
              sandbox_mode: true,
              debug_mode: false,
              feature_flags: {},
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/public/bootstrap") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              product_name: "SocionAI",
              short_name: "Socion",
              tagline: "UI Fixture",
              palette_tokens: {
                primary: "#4F46E5",
                primary_dark: "#6366F1",
                accent: "#0D9488",
              },
              navigation_schema: publishedFooterConfiguration
                ? { footer: publishedFooterConfiguration }
                : {},
              is_white_labeled: false,
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/branding/draft") {
        if (request.method() === "PUT") {
          const payload = request.postDataJSON() as {
            navigation_schema?: Record<string, unknown>;
          };
          savedNavigationSchema = payload.navigation_schema ?? {};
          await new Promise<void>((resolve) => {
            releaseDraftSave = resolve;
          });
        }
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: { ...draftBrand, navigation_schema: savedNavigationSchema },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/branding/versions") {
        await route.fulfill({
          status: 200,
          headers,
          json: { success: true, data: [], meta: null },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/cms/pages") {
        await route.fulfill({
          status: 200,
          headers,
          json: { success: true, data: [], meta: null },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/newsletter/subscribers") {
        const scope = url.searchParams.get("portal_scope") ?? "";
        newsletterScopes.push(scope);
        const fixtureSubscriber = {
          email: `${scope}-newsletter@local.test`,
          consented: true,
          subscribed: true,
          consented_at: "2026-12-30T00:00:00Z",
          created_at: "2026-12-30T00:00:00Z",
          source: "public_footer",
        };
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: scope === "customer" || scope === "partner"
              ? [fixtureSubscriber]
              : [],
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/branding/publish") {
        await new Promise<void>((resolve) => {
          releasePublish = resolve;
        });
        const footer = savedNavigationSchema.footer;
        publishedFooterConfiguration =
          footer && typeof footer === "object" && !Array.isArray(footer)
            ? (footer as Record<string, unknown>)
            : {};
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              ...draftBrand,
              id: "ui-fixture-published-brand",
              version: 2,
              status: "PUBLISHED",
              navigation_schema: savedNavigationSchema,
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/auth/logout") {
        await route.fulfill({
          status: 200,
          headers,
          json: { success: true, data: null, meta: null },
        });
        return;
      }
      await route.fulfill({
        status: 200,
        headers,
        json: { success: true, data: null, meta: null },
      });
    });

    const errors = attachRuntimeErrorGuard(page);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(ADMIN_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    // Desktop sidebar collapse toggle & sticky positioning
    const aside = page.locator("aside").first();
    const collapseBtn = page.getByTestId("app-shell-sidebar-collapse-btn");
    await expect(collapseBtn).toBeVisible();
    const sidebarPos = await aside.evaluate(
      (el) => getComputedStyle(el).position,
    );
    expect(sidebarPos).toBe("sticky");

    await expect(aside).toHaveAttribute("data-collapsed", "false");
    await collapseBtn.click();
    await expect(aside).toHaveAttribute("data-collapsed", "true");
    await collapseBtn.click();
    await expect(aside).toHaveAttribute("data-collapsed", "false");

    // Dark-mode sidebar background must NOT be legacy #14100C (rgb(20, 16, 12))
    await page.getByTestId("theme-toggle").first().click();
    await page.waitForTimeout(150);
    const sidebarBg = await aside.evaluate(
      (el) => getComputedStyle(el).backgroundColor,
    );
    expect(sidebarBg).not.toBe("rgb(20, 16, 12)");
    // Non-white-labeled legacy indigo from bootstrap must be ignored in favor of teal
    const primaryDark = await page.evaluate(() =>
      getComputedStyle(document.documentElement)
        .getPropertyValue("--socion-primary")
        .trim()
        .toLowerCase(),
    );
    expect(primaryDark).not.toBe("#4f46e5");
    expect(primaryDark).not.toBe("#6366f1");
    await page.getByTestId("theme-toggle").first().click();

    // Compact authenticated footer links + right padding clearance
    const appFooter = page.getByTestId("app-shell-footer");
    await expect(appFooter).toBeVisible();
    await expect(appFooter).toContainText("Privacy Policy");
    await expect(appFooter).toContainText("Terms");
    await expect(appFooter).toContainText("System Status");
    const footerPr = await appFooter.evaluate((el) =>
      parseFloat(getComputedStyle(el).paddingRight),
    );
    expect(footerPr).toBeGreaterThanOrEqual(80);

    // Command palette Ctrl+K + keyboard Escape close
    await page.keyboard.press("Control+k");
    await expect(page.getByTestId("app-shell-command-palette")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("app-shell-command-palette")).toBeHidden();

    // Mobile More sheet exposes TextScaleToggle & LocaleSwitcher
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByTestId("admin-nav-more").click();
    const moreSheet = page.getByTestId("admin-nav-more-sheet");
    await expect(moreSheet).toBeVisible();
    await expect(
      moreSheet.getByRole("button", { name: /text|AA|font/i }).first(),
    ).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(moreSheet).toBeHidden();

    await page.setViewportSize({ width: 1280, height: 800 });
    const governanceGroup = page.getByTestId("admin-nav-group-governance");
    if ((await governanceGroup.getAttribute("aria-expanded")) !== "true") {
      await governanceGroup.click();
    }
    await page.getByTestId("admin-nav-brand_studio").click();
    const brandStudio = page.getByTestId("admin-brand-studio-panel");
    await expect(brandStudio).toBeVisible();
    await brandStudio.getByRole("button", { name: "Footer & Social Links" }).click();
    await expect(brandStudio.getByTestId("admin-footer-editor")).toBeVisible();
    // Exercise visual social media CRUD controls (add, disable/enable, reorder, delete)
    await brandStudio.getByTestId("footer-add-social-btn").click();
    await brandStudio.getByTestId("footer-add-social-btn").click();
    await expect(brandStudio.getByTestId("footer-social-row-0")).toBeVisible();
    await expect(brandStudio.getByTestId("footer-social-row-1")).toBeVisible();
    await brandStudio.getByTestId("footer-social-toggle-0").click();
    await brandStudio.getByTestId("footer-social-down-0").click();
    await brandStudio.getByTestId("footer-social-delete-1").click();
    await expect(brandStudio.getByTestId("footer-social-row-1")).toHaveCount(0);
    // Switch to Advanced JSON to seed full multi-portal configuration
    await brandStudio.getByTestId("footer-toggle-raw-json").click();
    const footerEditor = brandStudio.locator("textarea");
    const footerConfiguration = {
      customer: {
        groups: [
          {
            title: "Customer Resources",
            links: [
              {
                label: "Platform guide",
                href: "/platform",
                icon: "document",
              },
            ],
          },
        ],
        social_links: [
          {
            label: "Community LinkedIn",
            href: "https://www.linkedin.com/company/example",
            icon: "linkedin",
            enabled: true,
            order: 1,
          },
        ],
        contact: { email: "help@example.test" },
        newsletter: { enabled: false },
      },
      partner: {
        groups: [
          {
            title: "Partner Resources",
            links: [
              {
                label: "Partner guide",
                href: "/partner-guide",
                icon: "globe",
              },
            ],
          },
        ],
        social_links: [],
      },
      admin: {
        groups: [
          {
            title: "Admin Resources",
            links: [
              {
                label: "Admin guide",
                href: "/admin-guide",
                icon: "shield",
              },
            ],
          },
        ],
        social_links: [],
      },
    };
    await footerEditor.fill(JSON.stringify(footerConfiguration, null, 2));
    const saveDraftButton = brandStudio.getByRole("button", {
      name: "Save Draft",
    });
    await saveDraftButton.click();
    await expect.poll(() => releaseDraftSave).toBeDefined();
    await expect(saveDraftButton).toHaveAttribute("aria-busy", "true");
    await expect(saveDraftButton.locator("svg.animate-spin")).toHaveCount(1);
    releaseDraftSave?.();
    await expect(page.getByText("Brand draft saved.")).toBeVisible();
    expect(savedNavigationSchema.footer).toEqual(footerConfiguration);

    const publishButton = brandStudio.getByRole("button", {
      name: "Publish Live",
    });
    await publishButton.click();
    await expect.poll(() => releasePublish).toBeDefined();
    await expect(publishButton).toHaveAttribute("aria-busy", "true");
    await expect(publishButton.locator("svg.animate-spin")).toHaveCount(1);
    releasePublish?.();
    await expect(
      page.getByText("Published Brand v2 live across all portals."),
    ).toBeVisible();

    const publicPage = await page.context().newPage();
    const publicErrors = attachRuntimeErrorGuard(publicPage);
    await mockAnonymousPublicApi(
      publicPage,
      publishedFooterConfiguration,
    );
    await publicPage.setViewportSize({ width: 1280, height: 800 });
    await publicPage.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(publicPage);
    const configuredFooter = publicPage.locator("footer").first();
    const platformGuide = configuredFooter.getByRole("link", {
      name: "Platform guide",
    });
    await expect(platformGuide).toHaveAttribute("href", "/platform");
    await expect(platformGuide.locator("img")).toHaveCount(1);
    await expect(
      configuredFooter.getByRole("link", { name: "Community LinkedIn" }),
    ).toHaveAttribute(
      "href",
      "https://www.linkedin.com/company/example",
    );
    await expect(configuredFooter.getByRole("link", { name: "help@example.test" }))
      .toHaveAttribute("href", "mailto:help@example.test");
    expect(publicErrors).toEqual([]);
    await publicPage.close();

    for (const [scope, portalUrl, label, otherLabel] of [
      ["partner", PARTNER_URL, "Partner guide", "Admin guide"],
      ["admin", ADMIN_URL, "Admin guide", "Partner guide"],
    ] as const) {
      const portalPage = await page.context().newPage();
      await mockAnonymousPublicApi(portalPage, publishedFooterConfiguration);
      await portalPage.setViewportSize({ width: 1280, height: 800 });
      await portalPage.goto(new URL("/about", portalUrl).toString(), {
        waitUntil: "domcontentloaded",
      });
      await settlePortalPage(portalPage);
      const portalFooter = portalPage.locator("footer").first();
      await expect(
        portalFooter.getByRole("link", { name: label }),
      ).toHaveAttribute("href", scope === "partner" ? "/partner-guide" : "/admin-guide");
      await expect(
        portalFooter.getByRole("link", { name: otherLabel }),
      ).toHaveCount(0);
      await expect(
        portalFooter.getByRole("link", { name: "Platform guide" }),
      ).toHaveCount(0);
      await portalPage.close();
    }

    const governanceGroupAfterFooter = page.getByTestId(
      "admin-nav-group-governance",
    );
    if ((await governanceGroupAfterFooter.getAttribute("aria-expanded")) !== "true") {
      await governanceGroupAfterFooter.click();
    }
    await page.getByTestId("admin-nav-cms_pages").click();
    await expect(page.getByText("Newsletter Subscribers")).toBeVisible();
    await expect(
      page.getByText("customer-newsletter@local.test"),
    ).toBeVisible();
    await page.getByLabel("Subscriber list").selectOption("partner");
    await expect(
      page.getByText("partner-newsletter@local.test"),
    ).toBeVisible();
    await expect(
      page.getByText("customer-newsletter@local.test"),
    ).toHaveCount(0);
    expect(newsletterScopes).toContain("customer");
    expect(newsletterScopes).toContain("partner");

    await page.getByTestId("admin-user-menu-trigger").click();
    const logoutButton = page.getByTestId("admin-logout-btn");
    await expect(logoutButton.locator("svg")).toHaveCount(1);
    await logoutButton.click();
    await expect(page.getByTestId("admin-nav-overview")).toBeHidden();

    expect(errors).toEqual([]);
  });

  test("admin and partner landing pages render security-safe public experiences with dynamic footers and auth navigation", async ({
    page,
  }) => {
    const adminErrors = attachRuntimeErrorGuard(page);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(ADMIN_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    await expect(page.getByTestId("admin-public-landing")).toBeVisible();
    await expect(page.getByTestId("admin-landing-signin-btn")).toBeVisible();
    await expect(page.getByTestId("admin-landing-bootstrap-btn")).toHaveCount(0);
    await expect(page.getByTestId("admin-public-header-bootstrap-btn")).toHaveCount(0);
    await expect(page.locator("footer").first()).toBeVisible();
    await page.getByTestId("admin-landing-signin-btn").click();
    await expect(page.getByTestId("admin-auth-modal")).toBeVisible();
    await expect(page.getByTestId("admin-modal-password")).toBeVisible();
    await expect(page.getByTestId("admin-tab-bootstrap")).toHaveCount(0);
    await page.getByTestId("admin-auth-modal-close").click();
    await expect(page.getByTestId("admin-public-landing")).toBeVisible();
    expect(adminErrors).toEqual([]);

    const partnerErrors = attachRuntimeErrorGuard(page);
    await page.goto(PARTNER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    await expect(page.getByTestId("partner-public-landing")).toBeVisible();
    await expect(page.locator("footer").first()).toBeVisible();
    await expect(page.locator("footer").first().locator("#footer-newsletter-email")).toBeVisible();
    const overviewTab = page.getByRole("tab", { name: "Overview" });
    await expect(overviewTab).toHaveAttribute("aria-selected", "true");
    await overviewTab.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("tab", { name: "Bookings" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await page.getByTestId("partner-landing-signin-btn").click();
    await expect(page.getByTestId("partner-auth-modal")).toBeVisible();
    await expect(page.getByTestId("partner-modal-password")).toBeVisible();
    await expect(page.getByTestId("partner-modal-submit")).toBeVisible();
    expect(partnerErrors).toEqual([]);
  });

  test("newsletter unsubscribe renders distinct expired link guidance", async ({ page }) => {
    const token = "y".repeat(64);
    await page.route("**/api/v1/public/newsletter/unsubscribe", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          success: true,
          data: { unsubscribed: false, reason: "expired" },
          meta: null,
        }),
      });
    });
    await page.goto(`${ADMIN_URL}/newsletter/unsubscribe#token=${token}`, {
      waitUntil: "domcontentloaded",
    });
    await page.getByRole("button", { name: "Unsubscribe" }).click();
    await expect(page.locator("main [role='alert']")).toContainText("expired");
  });

  test("clicking brand logo in header and footer returns to home/landing page across all portals", async ({
    page,
  }) => {
    for (const [label, portalUrl] of [
      ["customer", CUSTOMER_URL],
      ["partner", PARTNER_URL],
      ["admin", ADMIN_URL],
    ] as const) {
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.goto(`${portalUrl}/about`, { waitUntil: "domcontentloaded" });
      await settlePortalPage(page);

      const headerLogo = page.locator("header").first().getByTestId("socion-brand-logo");
      await expect(headerLogo, `${label} header brand logo visible`).toBeVisible();
      await headerLogo.click();
      await expect(page, `${label} header brand logo navigates home`).toHaveURL(
        new RegExp(`^${new URL(portalUrl).origin}/?$`),
      );

      await page.goto(`${portalUrl}/about`, { waitUntil: "domcontentloaded" });
      await settlePortalPage(page);

      const footerLogo = page.locator("footer").first().getByTestId("socion-brand-logo");
      await footerLogo.scrollIntoViewIfNeeded();
      await footerLogo.click();
      await expect(page, `${label} footer brand logo navigates home`).toHaveURL(
        new RegExp(`^${new URL(portalUrl).origin}/?$`),
      );
    }
  });
});
