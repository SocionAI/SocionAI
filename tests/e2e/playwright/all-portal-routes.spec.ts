import { expect, test } from "@playwright/test";

const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://127.0.0.1:3000";
const PARTNER_URL = process.env.PARTNER_URL ?? "http://127.0.0.1:3001";
const ADMIN_URL = process.env.ADMIN_URL ?? "http://127.0.0.1:3002";

interface PortalRouteCheck {
  portal: string;
  baseUrl: string;
  routes: string[];
}

const PORTAL_ROUTE_CHECKS: PortalRouteCheck[] = [
  {
    portal: "Customer Portal",
    baseUrl: CUSTOMER_URL,
    routes: [
      "/",
      "/features",
      "/integrations-overview",
      "/ai-architecture",
      "/solutions",
      "/mobile-apps",
      "/about",
      "/pricing",
      "/blog",
      "/security",
      "/contact",
      "/status",
      "/privacy",
      "/terms",
      "/refund-policy",
      "/data-deletion",
      "/acceptable-use",
      "/cookies",
    ],
  },
  {
    portal: "Partner Portal",
    baseUrl: PARTNER_URL,
    routes: [
      "/",
      "/capabilities",
      "/mobile-apps",
      "/about",
      "/pricing",
      "/security",
      "/contact",
      "/status",
      "/acceptable-use",
      "/privacy",
      "/terms",
      "/refund-policy",
      "/data-deletion",
      "/cookies",
    ],
  },
  {
    portal: "Admin Portal",
    baseUrl: ADMIN_URL,
    routes: [
      "/",
      "/security-controls",
      "/operations-scope",
      "/pricing",
      "/security",
      "/about",
      "/status",
      "/contact",
      "/acceptable-use",
      "/privacy",
      "/terms",
      "/refund-policy",
      "/data-deletion",
      "/cookies",
    ],
  },
];

for (const portal of PORTAL_ROUTE_CHECKS) {
  test.describe(`${portal.portal} header, submenu, and footer dedicated pages`, () => {
    test("all public routes return HTTP 200 with unique H1 titles and zero anchor-only /# links", async ({
      page,
    }) => {
      const pageErrors: string[] = [];
      const seenHeadings = new Set<string>();
      page.on("pageerror", (err) => pageErrors.push(String(err)));

      for (const route of portal.routes) {
        const res = await page.goto(`${portal.baseUrl}${route}`, {
          waitUntil: "domcontentloaded",
        });
        expect(res?.status(), `HTTP status for ${portal.baseUrl}${route}`).toBe(200);

        await page.locator("h1").first().waitFor({ state: "visible", timeout: 15000 });
        const h1Text = (await page.locator("h1").first().innerText()).trim();
        expect(h1Text.length, `Missing H1 on ${route}`).toBeGreaterThan(3);
        expect(
          seenHeadings.has(h1Text),
          `Duplicate H1 "${h1Text}" found on ${route}`,
        ).toBe(false);
        seenHeadings.add(h1Text);

        // Ensure zero /# anchor links inside header/footer on public pages
        const anchorLinks = await page
          .locator('header a[href*="/#"], footer a[href*="/#"]')
          .count();
        expect(anchorLinks, `Anchor-only /# link found on ${portal.baseUrl}${route}`).toBe(0);
      }

      expect(pageErrors).toEqual([]);
    });

    test("header navigation and footer render cleanly on mobile portrait (390x844)", async ({
      page,
    }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(`${portal.baseUrl}/`, { waitUntil: "domcontentloaded" });
      await expect(page.locator("header")).toBeVisible({ timeout: 15000 });
      await expect(page.locator("footer")).toBeVisible({ timeout: 15000 });
      const overflowX = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 2,
      );
      expect(overflowX).toBe(false);
    });
  });
}
