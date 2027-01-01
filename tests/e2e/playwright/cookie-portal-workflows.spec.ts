import type { BrowserContext, Page, TestInfo } from "@playwright/test";
import {
  completeEmailOtpChallengeIfPrompted,
  expect,
  openCustomerAuthGate,
  test,
  sensitivePortalOptions,
} from "./fixtures";
import { completePortalCaptcha } from "./portal-captcha";
import {
  localOrigin,
  seedAccount,
  verifyMobileHeaderLayout,
  type Portal,
  type SeedAccount,
} from "./portal-runtime";

// Credential-bearing tests retain only explicitly sanitized evidence.
test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

async function enterSeedCredentials(
  page: Page,
  portal: Portal,
  account: SeedAccount,
): Promise<void> {
  try {
    // Evaluate has no credential-bearing action title, unlike fill(password).
    await page.evaluate(
      ({ prefix, credentials }) => {
        const email = document.querySelector<HTMLInputElement>(
          `[data-testid="${prefix}-modal-identifier"]`,
        );
        const password = document.querySelector<HTMLInputElement>(
          `[data-testid="${prefix}-modal-password"]`,
        );
        const setter = Object.getOwnPropertyDescriptor(
          HTMLInputElement.prototype,
          "value",
        )?.set;
        if (!email || !password || !setter)
          throw new Error("Credential controls are unavailable.");
        for (const [input, value] of [
          [email, credentials.email],
          [password, credentials.password],
        ] as const) {
          setter.call(input, value);
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.dispatchEvent(new Event("change", { bubbles: true }));
        }
      },
      { prefix: portal, credentials: account },
    );
  } catch {
    throw new Error(
      "Credential entry failed; sensitive action details were removed.",
    );
  }
}

async function clearCredentialControl(page: Page): Promise<void> {
  await page
    .evaluate(() => {
      const input = document.querySelector<HTMLInputElement>(
        'input[type="password"]',
      );
      const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype,
        "value",
      )?.set;
      if (input && setter) {
        setter.call(input, "");
        input.dispatchEvent(new Event("input", { bubbles: true }));
      }
    })
    .catch(() => undefined);
}

async function storageShape(page: Page, storageKey: string) {
  return page.evaluate((key) => {
    const raw = window.localStorage.getItem(key);
    let keys: string[] = [];
    let preferenceIsString = false;
    try {
      const value: unknown = JSON.parse(raw ?? "null");
      if (value && typeof value === "object" && !Array.isArray(value)) {
        keys = Object.keys(value).sort();
        preferenceIsString =
          "activeOrgId" in value && typeof value.activeOrgId === "string";
      }
    } catch {
      /* Return only a failed shape, never raw storage. */
    }
    const containsJwt = Object.keys(window.localStorage).some((entry) =>
      /eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/.test(
        window.localStorage.getItem(entry) ?? "",
      ),
    );
    return { exists: raw !== null, keys, preferenceIsString, containsJwt };
  }, storageKey);
}

async function verifyCookieFlags(
  context: BrowserContext,
  testInfo: TestInfo,
): Promise<void> {
  const flags = (await context.cookies("http://localhost:8000/api/v1/auth/me"))
    .filter(({ name }) => ["access_token", "refresh_token"].includes(name))
    .map(({ name, httpOnly, sameSite }) => ({ name, httpOnly, sameSite }))
    .sort((left, right) => left.name.localeCompare(right.name));
  expect(flags).toEqual([
    { name: "access_token", httpOnly: true, sameSite: "Strict" },
    { name: "refresh_token", httpOnly: true, sameSite: "Strict" },
  ]);
  await testInfo.attach("session-cookie-flags", {
    body: JSON.stringify(flags),
    contentType: "application/json",
  });
}

async function openPortalAuthModal(page: Page, portal: Portal): Promise<void> {
  if (portal === "customer") {
    await openCustomerAuthGate(page);
    return;
  }
  const submit = page.getByTestId("admin-modal-submit");
  const adminSignIn = page.getByTestId("admin-landing-signin-btn");
  await Promise.race([
    submit.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
    adminSignIn.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
  ]);
  if (!(await submit.isVisible().catch(() => false)) && (await adminSignIn.isVisible().catch(() => false))) {
    await adminSignIn.click();
  }
}

for (const portal of ["admin", "customer"] as const) {
  test(`${portal} real cookie login, reload and logout`, async ({
    page,
    context,
    realApi,
  }, testInfo) => {
    const account = seedAccount(portal);
    const portalUrl = localOrigin(
      portal === "admin" ? "ADMIN_URL" : "CUSTOMER_URL",
    );
    const storageKey = `socionai_${portal}_session`;
    const observed = realApi;
    const signedIn = page.getByTestId(`${portal}-user-menu-trigger`);
    const signIn = page.getByTestId(`${portal}-modal-submit`);
    await page.goto(portalUrl.origin);
    await openPortalAuthModal(page, portal);
    await expect(signIn).toBeVisible();
    await expect(
      page.getByTestId("socion-brand-logo").first(),
    ).toBeVisible();
    await observed.idle();
    observed.assertHealthy();
    observed.setPhase("authenticated");

    const login = page
      .waitForResponse(
        (response) =>
          new URL(response.url()).pathname === "/api/v1/auth/login" &&
          response.request().method() === "POST",
        { timeout: 30_000 },
      )
      .catch(() => null);
    try {
      await enterSeedCredentials(page, portal, account);
      await completePortalCaptcha(page);
      await signIn.click();
    } catch {
      throw new Error(
        "Seeded sign-in could not be submitted; sensitive action details were removed.",
      );
    } finally {
      await clearCredentialControl(page);
    }
    expect(
      (await login)?.status(),
      "Seeded sign-in must reach the real API successfully",
    ).toBe(200);
    await completeEmailOtpChallengeIfPrompted(page, account.email, portal);
    await expect(signedIn).toBeVisible();
    await expect(signedIn).toHaveAttribute("aria-label", `Account menu for ${account.email}`);
    if (portal === "admin")
      await expect(page.getByTestId("admin-kpi-orgs")).toBeVisible();
    else {
      await expect(page.getByTestId("dash-kpi-connected")).toBeVisible();
    }
    await observed.idle();
    await verifyCookieFlags(context, testInfo);
    expect(await storageShape(page, storageKey)).toEqual({
      exists: true,
      keys: ["activeOrgId"],
      preferenceIsString: true,
      containsJwt: false,
    });
    expect(
      await page.evaluate(() =>
        /(?:^|;\s*)(?:access_token|refresh_token)=/.test(document.cookie),
      ),
    ).toBe(false);
    await page.screenshot({
      path: testInfo.outputPath(`${portal}-signed-in.png`),
      fullPage: true,
    });

    // Harmless legacy markers verify the real bootstrap removes old token fields.
    await page.evaluate((key) => {
      const current: unknown = JSON.parse(
        window.localStorage.getItem(key) ?? "{}",
      );
      const activeOrgId =
        current &&
        typeof current === "object" &&
        "activeOrgId" in current &&
        typeof current.activeOrgId === "string"
          ? current.activeOrgId
          : null;
      window.localStorage.setItem(
        key,
        JSON.stringify({
          activeOrgId,
          accessToken: "legacy-access-placeholder",
          refreshToken: "legacy-refresh-placeholder",
        }),
      );
    }, storageKey);
    await expect(
      page.getByTestId("socion-brand-logo").first(),
    ).toBeVisible();
    await page.reload();
    await expect(signedIn).toBeVisible();
    await expect(signedIn).toHaveAttribute("aria-label", `Account menu for ${account.email}`);
    await observed.idle();
    expect(await storageShape(page, storageKey)).toEqual({
      exists: true,
      keys: ["activeOrgId"],
      preferenceIsString: true,
      containsJwt: false,
    });

    await signedIn.click();
    await page.getByTestId("theme-toggle").first().click();
    await page.keyboard.press("Escape");
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.setViewportSize({ width: 390, height: 844 });
    await verifyMobileHeaderLayout(page);
    await expect(signedIn).toBeVisible();
    expect(
      (await signedIn.boundingBox())?.height ?? 0,
    ).toBeGreaterThanOrEqual(40);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBe(true);
    await page.screenshot({
      path: testInfo.outputPath(`${portal}-authenticated-dark-mobile.png`),
      fullPage: true,
    });

    await signedIn.click();
    await expect(page.getByTestId(`${portal}-user-email`)).toHaveText(account.email);
    const mobileLogout = page.getByTestId(`${portal}-logout-btn`);
    await expect(mobileLogout).toBeVisible();
    expect(
      (await mobileLogout.boundingBox())?.height ?? 0,
    ).toBeGreaterThanOrEqual(40);

    const logout = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/auth/logout" &&
        response.request().method() === "POST",
      { timeout: 30_000 },
    );
    await mobileLogout.click();
    expect((await logout).status()).toBe(200);
    await openPortalAuthModal(page, portal);
    await expect(signIn).toBeVisible();
    observed.setPhase("anonymous");
    await observed.idle();
    await expect(
      page.getByTestId("socion-brand-logo").first(),
    ).toBeVisible();
    await page.waitForLoadState("networkidle").catch(() => undefined);
    await page.reload();
    await openPortalAuthModal(page, portal);
    await expect(signIn).toBeVisible();
    await expect(signedIn).toHaveCount(0);
    await observed.idle();
    expect(await storageShape(page, storageKey)).toEqual({
      exists: false,
      keys: [],
      preferenceIsString: false,
      containsJwt: false,
    });
    const remainingSessionCookieNames = (
      await context.cookies("http://localhost:8000/api/v1/auth/me")
    )
      .filter(({ name }) => ["access_token", "refresh_token"].includes(name))
      .map(({ name }) => name);
    expect(remainingSessionCookieNames).toEqual([]);
    await expect
      .poll(() =>
        page.evaluate(() => {
          const input = document.querySelector<HTMLInputElement>(
            'input[type="password"]',
          );
          return input !== null && input.value.length === 0;
        }),
      )
      .toBe(true);
    await page.screenshot({
      path: testInfo.outputPath(`${portal}-signed-out.png`),
      fullPage: true,
    });
    observed.assertHealthy();
  });
}
