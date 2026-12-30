import {
  expect,
  type BrowserContext,
  type Locator,
  type Page,
  type Request,
} from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { ownedStorageRequest } from "./portal-storage.mts";
import { isCancelledCreativeRead, transportFailureCategory } from "./portal-transport.mts";

export type Portal = "admin" | "customer" | "partner";
type Phase = "anonymous" | "authenticated";
export type SeedAccount = { email: string; password: string };

function requestIsEventStream(request: Request): boolean {
  return (
    request.method() === "GET" &&
    new URL(request.url()).pathname === "/api/v1/realtime/events"
  );
}

const compiledApi = new URL("http://localhost:8000");
const defaults = {
  CUSTOMER_URL: "http://localhost:3000",
  PARTNER_URL: "http://localhost:3001",
  ADMIN_URL: "http://localhost:3002",
  API_URL: compiledApi.origin,
};

export function isolatedPortalWorkflows(): boolean {
  return process.env.E2E_ISOLATED_PORTAL_WORKFLOWS === "1";
}

export function localOrigin(variable: keyof typeof defaults): URL {
  let url: URL;
  try {
    url = new URL(process.env[variable] ?? defaults[variable]);
  } catch {
    throw new Error(`${variable} must identify a loopback service.`);
  }
  if (
    url.protocol !== "http:" ||
    !["localhost", "127.0.0.1", "[::1]"].includes(url.hostname) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== "/"
  ) {
    throw new Error(
      `${variable} must be a credential-free literal loopback HTTP origin.`,
    );
  }
  return url;
}

let seedDefinitions: string[] | undefined;

export function seedAccount(portal: Portal): SeedAccount {
  if (!seedDefinitions) {
    const source = readFileSync(
      path.join(process.cwd(), "scripts", "seed_default_accounts.py"),
      "utf8",
    );
    const definitions = source.match(
      /DEFAULT_ROLES[^=]*=\s*\[([\s\S]*?)\n\]/,
    )?.[1];
    seedDefinitions = definitions?.match(/\{[\s\S]*?\n\s*\}/g) ?? [];
  }
  const seedRole: Record<Portal, string> = {
    admin: '"PLATFORM_ADMIN (ENTERPRISE OWNER)"',
    customer: '"OWNER (Standard Org)"',
    partner: '"AGENCY OWNER (Agency Org)"',
  };
  const row = seedDefinitions.find((entry) => entry.includes(seedRole[portal]));
  if (!row)
    throw new Error("The configured seeded browser account is unavailable.");
  const field = (name: "email" | "password"): string => {
    const override =
      process.env[`E2E_${portal.toUpperCase()}_${name.toUpperCase()}`];
    if (override !== undefined) return override;
    const literal = row.match(
      new RegExp(`"${name}"\\s*:\\s*("(?:[^"\\\\]|\\\\.)*")`),
    )?.[1];
    if (!literal)
      throw new Error("The configured seeded browser account is incomplete.");
    const value: unknown = JSON.parse(literal);
    if (typeof value !== "string" || !value)
      throw new Error("Invalid seeded browser account field.");
    return value;
  };
  return { email: field("email"), password: field("password") };
}

export interface PortalRuntime {
  errors: string[];
  setPhase(next: Phase): void;
  idle(): Promise<void>;
  assertHealthy(): void;
}

const pageRuntimes = new WeakMap<Page, PortalRuntime>();

/**
 * Resolves a test id to its rendered copy. Shared table panels render a hidden mobile card
 * list alongside the desktop table, so in-cell controls appear twice in the DOM; the hidden
 * copy is first in document order and would never receive a click.
 */
export function visibleTestId(page: Page, testId: string): Locator {
  return page.locator(`[data-testid="${testId}"]:visible`);
}

export async function settlePortalPage(page: Page): Promise<void> {
  const banner = page.getByTestId("environment-banner");
  if (await banner.count()) {
    await expect(banner).toHaveAttribute("data-env-verified", "true", {
      timeout: 20_000,
    });
  }
  await pageRuntimes.get(page)?.idle();
}

export async function verifyMobileHeaderLayout(page: Page): Promise<void> {
  const viewportWidth = await page.evaluate(() => window.innerWidth);
  await expect
    .poll(async () => {
      const box = await page.getByTestId("app-shell-actions").boundingBox();
      return box ? box.x + box.width : Infinity;
    })
    .toBeLessThanOrEqual(viewportWidth + 1);
  const context = await page.getByTestId("app-shell-context").boundingBox();
  const actions = await page.getByTestId("app-shell-actions").boundingBox();
  const logo = await page
    .getByTestId("socion-brand-logo")
    .first()
    .boundingBox();
  if (!context || !actions || !logo)
    throw new Error("The mobile workspace header is incomplete.");
  // Narrow viewports stack the context row above the actions row; wider ones keep both in one
  // row. Either layout is valid as long as the regions never overlap or leave the viewport.
  const stacked = actions.y >= context.y + context.height - 1;
  if (stacked) {
    expect(context.x + context.width).toBeLessThanOrEqual(viewportWidth + 1);
  } else {
    expect(context.x + context.width).toBeLessThanOrEqual(actions.x + 1);
  }
  expect(actions.x + actions.width).toBeLessThanOrEqual(viewportWidth + 1);
  expect(logo.x).toBeGreaterThanOrEqual(context.x - 1);
  expect(logo.x + logo.width).toBeLessThanOrEqual(
    context.x + context.width + 1,
  );
  const cmdTrigger = await page
    .getByTestId("app-shell-command-trigger")
    .boundingBox();
  if (cmdTrigger) {
    expect(cmdTrigger.x).toBeGreaterThanOrEqual(0);
    expect(cmdTrigger.x + cmdTrigger.width).toBeLessThanOrEqual(
      viewportWidth + 1,
    );
  }
  const switcher = page.getByTestId("customer-org-switcher");
  if (await switcher.count()) {
    const box = await switcher.boundingBox();
    if (!box) throw new Error("The mobile workspace selector is unavailable.");
    expect(box.x).toBeGreaterThanOrEqual(logo.x + logo.width);
    expect(box.x + box.width).toBeLessThanOrEqual(
      context.x + context.width + 1,
    );
    expect(box.width).toBeGreaterThan(0);
  }
}

function runtimeMonitor(apiOrigins: Set<string>) {
  const errors: string[] = [];
  const activeRequests = new Set<Request>();
  const handledResponses = new WeakSet<Request>();
  const openedStreams = new WeakSet<Request>();
  const expectedAnonymousConsoleErrors = new Map<string, number>();
  let phase: Phase = "anonymous";

  function anonymousAuthentication(request: Request, url: URL): boolean {
    return (
      apiOrigins.has(url.origin) &&
      !url.search &&
      ((request.method() === "GET" && url.pathname === "/api/v1/auth/me") ||
        (request.method() === "POST" &&
          url.pathname === "/api/v1/auth/refresh"))
    );
  }

  function responseStatus(request: Request, status: number): void {
    if (handledResponses.has(request)) return;
    handledResponses.add(request);
    const url = new URL(request.url());
    if (
      phase === "anonymous" &&
      status === 401 &&
      anonymousAuthentication(request, url)
    ) {
      expectedAnonymousConsoleErrors.set(
        url.href,
        (expectedAnonymousConsoleErrors.get(url.href) ?? 0) + 1,
      );
    } else if (status >= 300) {
      errors.push(
        `Unexpected API response: ${request.method()} ${url.pathname} HTTP ${status}`,
      );
    }
    if (status >= 200 && status < 300 && apiOrigins.has(url.origin)) {
      if (
        (request.method() === "POST" &&
          ["/api/v1/auth/login", "/api/v1/auth/register"].includes(
            url.pathname,
          )) ||
        (request.method() === "GET" && url.pathname === "/api/v1/auth/me")
      )
        phase = "authenticated";
      if (request.method() === "POST" && url.pathname === "/api/v1/auth/logout")
        phase = "anonymous";
    }
  }

  const runtime: PortalRuntime = {
    errors,
    setPhase(next): void {
      phase = next;
    },
    async idle(): Promise<void> {
      await expect.poll(() => activeRequests.size, { timeout: 20_000 }).toBe(0);
    },
    assertHealthy(): void {
      expect(
        errors,
        "Unexpected real-flow browser or network failures",
      ).toEqual([]);
    },
  };

  function attach(page: Page): void {
    if (pageRuntimes.has(page)) return;
    pageRuntimes.set(page, runtime);
    page.on("pageerror", () =>
      errors.push("An unhandled browser error occurred."),
    );
    page.on("console", (message) => {
      if (!["error", "warning"].includes(message.type())) return;
      const source = message.location().url;
      const remaining = expectedAnonymousConsoleErrors.get(source) ?? 0;
      if (
        message.type() === "error" &&
        remaining > 0 &&
        /^Failed to load resource:.*status of 401\b/.test(message.text())
      ) {
        expectedAnonymousConsoleErrors.set(source, remaining - 1);
        return;
      }
      errors.push(`Unexpected browser console ${message.type()}.`);
    });
    page.on("requestfailed", (request) => {
      const url = new URL(request.url());
      if (
        apiOrigins.has(url.origin) &&
        isCancelledCreativeRead(request.method(), url.pathname, request.failure()?.errorText)
      ) return;
      if (
        openedStreams.has(request) &&
        request.failure()?.errorText === "net::ERR_ABORTED"
      )
        return;
      const reason =
        request.failure()?.errorText.match(/(?:net::)?ERR_[A-Z_]+/)?.[0] ??
        "unclassified";
      errors.push(
        `Browser network failure: ${request.method()} ${url.pathname} (${reason})`,
      );
    });
    page.on("response", (response) => {
      const url = new URL(response.url());
      if (
        apiOrigins.has(url.origin) &&
        requestIsEventStream(response.request()) &&
        response.status() === 200 &&
        response.headers()["content-type"]?.startsWith("text/event-stream")
      ) {
        openedStreams.add(response.request());
      }
      if (url.pathname.startsWith("/api/v1/"))
        responseStatus(response.request(), response.status());
      else if (response.status() >= 400) {
        errors.push(
          `Browser resource failure: ${url.pathname} HTTP ${response.status()}`,
        );
      }
    });
  }

  return { runtime, activeRequests, responseStatus, attach };
}

export function runtimeErrors(page: Page): string[] {
  const existing = pageRuntimes.get(page);
  if (existing) return existing.errors;
  const monitor = runtimeMonitor(
    new Set([compiledApi.origin, localOrigin("API_URL").origin]),
  );
  monitor.attach(page);
  return monitor.runtime.errors;
}

export async function observeRealApi(
  context: BrowserContext,
  page: Page,
): Promise<PortalRuntime> {
  let sessionAccessToken: string | undefined;
  const target = localOrigin("API_URL");
  const frontOrigins = [
    localOrigin("ADMIN_URL"),
    localOrigin("CUSTOMER_URL"),
    localOrigin("PARTNER_URL"),
  ];
  if (process.env.MOBILE_URL?.trim()) {
    frontOrigins.push(localOrigin("MOBILE_URL"));
  }
  if (frontOrigins.some((origin) => origin.hostname !== compiledApi.hostname)) {
    throw new Error(
      "Portal URLs must use localhost so Strict cookies remain same-site with the compiled API origin.",
    );
  }
  const allowedOrigins = new Set(
    [...frontOrigins, compiledApi, target].map((url) => url.origin),
  );
  const storageOrigin = process.env.E2E_STORAGE_URL ?? "";
  const storageBucket = process.env.E2E_STORAGE_BUCKET ?? "";
  let storageProbe: URL;
  try {
    storageProbe = new URL(`/${storageBucket}/probe`, storageOrigin);
  } catch {
    throw new Error(
      "Real portal workflows require invocation-owned loopback storage.",
    );
  }
  if (!ownedStorageRequest(storageProbe, "GET", storageOrigin, storageBucket)) {
    throw new Error(
      "Real portal workflows require invocation-owned loopback storage.",
    );
  }
  const monitor = runtimeMonitor(allowedOrigins);
  monitor.attach(page);
  context.on("page", monitor.attach);

  // Only actual loopback services are allowed, including assets and popup traffic.
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (
      ["data:", "blob:"].includes(url.protocol) ||
      allowedOrigins.has(url.origin) ||
      ownedStorageRequest(
        url,
        route.request().method(),
        storageOrigin,
        storageBucket,
      )
    ) {
      await route.continue();
      return;
    }
    monitor.runtime.errors.push(
      "An unexpected external browser request was blocked.",
    );
    await route.abort("blockedbyclient");
  });
  await context.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const source = new URL(request.url());
    const operation = `${request.method()} ${source.pathname}`;
    if (!allowedOrigins.has(source.origin)) {
      monitor.runtime.errors.push(
        "An unexpected external API request was blocked.",
      );
      await route.abort("blockedbyclient");
      return;
    }
    // Streaming responses must remain connected to the browser. route.fetch buffers the body.
    if (requestIsEventStream(request)) {
      const headers = await request.allHeaders();
      delete headers.host;
      // The isolated API has a different origin from the compiled browser API.
      // Forward the actual session token issued by the real login/refresh response.
      if (sessionAccessToken)
        headers.authorization = `Bearer ${sessionAccessToken}`;
      await route.continue({
        url: `${target.origin}${source.pathname}${source.search}`,
        headers,
      });
      return;
    }
    monitor.activeRequests.add(request);
    try {
      const headers = await request.allHeaders();
      delete headers.host;
      // The fixed local TCP bridge uses a fresh upstream HTTP connection per
      // operation. Keep cookie, origin, body and idempotency headers unchanged.
      headers.connection = "close";
      // Keep the browser's actual Cookie/Origin, including an absent Cookie header.
      headers.cookie = headers.cookie ?? "";
      const response = await route.fetch({
        url: `${target.origin}${source.pathname}${source.search}`,
        headers,
        method: request.method(),
        postData: request.postDataBuffer() ?? undefined,
        maxRedirects: 0,
        maxRetries: 0,
        timeout: 20_000,
      });
      try {
        if (response.ok() && request.method() === "POST") {
          if (
            [
              "/api/v1/auth/login",
              "/api/v1/auth/refresh",
              "/api/v1/auth/register",
            ].includes(source.pathname)
          ) {
            const body: unknown = await response.json();
            if (
              typeof body === "object" &&
              body !== null &&
              "data" in body &&
              typeof body.data === "object" &&
              body.data !== null &&
              "access_token" in body.data &&
              typeof body.data.access_token === "string"
            )
              sessionAccessToken = body.data.access_token;
          } else if (source.pathname === "/api/v1/auth/logout")
            sessionAccessToken = undefined;
        }
        monitor.responseStatus(request, response.status());
        // Preserve the real body, status, CORS and every Set-Cookie header.
        await route.fulfill({ response });
      } finally {
        await response.dispose();
      }
    } catch (error) {
      monitor.runtime.errors.push(
        `Real API transport failed: ${operation} (${transportFailureCategory(error)})`,
      );
      await route.abort("failed").catch(() => undefined);
    } finally {
      monitor.activeRequests.delete(request);
    }
  });
  return monitor.runtime;
}

export async function clickPortalNav(
  page: Page,
  prefix: "admin-nav" | "customer-nav",
  tabId: string,
): Promise<void> {
  const navItem = page.getByTestId(`${prefix}-${tabId}`);
  if (await navItem.isVisible()) {
    await navItem.click();
    return;
  }
  const collapsedGroups = page.locator(
    `[data-testid^="${prefix}-group-"][aria-expanded="false"]`,
  );
  const count = await collapsedGroups.count();
  for (let i = 0; i < count; i += 1) {
    const groupBtn = collapsedGroups.first();
    if (await groupBtn.isVisible()) {
      await groupBtn.click();
      if (await navItem.isVisible()) {
        await navItem.click();
        return;
      }
    }
  }
  await navItem.click();
}
