import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import {
  customerSetup,
  ensureSandboxPlan,
  publicApi,
  requireIdentifier,
} from "./automation-browser-helpers";
import {
  expect,
  registerCustomerPortalAccount,
  sensitivePortalOptions,
  test,
} from "./fixtures";
import { localOrigin, observeRealApi } from "./portal-runtime";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0, timeout: 180_000 });

async function search(page: Page, query: string): Promise<string[]> {
  const trigger = page.getByTestId("app-shell-command-trigger");
  await trigger.click();
  const responsePromise = page.waitForResponse(
    (response) => {
      const url = new URL(response.url());
      return (
        url.pathname === "/api/v1/platform/search" &&
        url.searchParams.get("q") === query
      );
    },
    { timeout: 20_000 },
  );
  await page.getByTestId("app-shell-command-input").fill(query);
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const body = (await response.json()) as {
    data: { results: { title: string }[] };
  };
  const dialog = page.getByTestId("app-shell-command-palette");
  for (const result of body.data.results) {
    await expect(dialog.getByText(result.title, { exact: true })).toBeVisible();
  }
  await page.keyboard.press("Escape");
  return body.data.results.map((result) => result.title);
}

test("global search respects organization and business assignments", async ({
  page,
  browser,
  realApi,
}) => {
  const memberContext = await browser.newContext({ serviceWorkers: "block" });
  const memberPage = await memberContext.newPage();
  const memberRuntime = await observeRealApi(memberContext, memberPage);
  const label = `SearchScope-${randomUUID()}`;
  const email = `search-member-${randomUUID()}@e2e.example.com`;
  try {
    const owner = await customerSetup(page, realApi, label, false);
    // The second account owns a separate organization with a matching record.
    // Register it through the same isolated browser flow used by other workflows.
    await registerCustomerPortalAccount(memberPage, {
      email,
      fullName: "Search Member",
      orgName: `External ${label}`,
    });
    const memberOrg = requireIdentifier(
      await memberPage.evaluate(() => {
        const raw = localStorage.getItem("socionai_customer_session");
        return raw
          ? (JSON.parse(raw) as { activeOrgId: string }).activeOrgId
          : "";
      }),
    );
    const profile = await publicApi<{ user: { id: string } }>(
      memberPage,
      memberOrg,
      "/api/v1/auth/me",
    );
    const outsideName = `${label} outside`;
    // A separate organization needs an active plan before creating a business.
    await ensureSandboxPlan(memberPage, memberOrg);
    await publicApi(memberPage, memberOrg, "/api/v1/businesses", "POST", {
      organization_id: memberOrg,
      name: outsideName,
      timezone: "UTC",
      country: "US",
    });
    const hiddenName = `${label} unassigned`;
    await publicApi(page, owner.organizationId, "/api/v1/businesses", "POST", {
      organization_id: owner.organizationId,
      name: hiddenName,
      timezone: "UTC",
      country: "US",
    });
    const accessCookie = (
      await memberContext.cookies(
        "http://localhost:8000/api/v1/platform/search",
      )
    ).find((cookie) => cookie.name === "access_token");
    if (!accessCookie)
      throw new Error("The isolated member session cookie is unavailable.");
    const denied = await memberContext.request.get(
      `${localOrigin("API_URL").origin}/api/v1/platform/search?q=${encodeURIComponent(label)}`,
      {
        headers: {
          Cookie: `access_token=${accessCookie.value}`,
          "X-Organization-ID": owner.organizationId,
        },
      },
    );
    expect(denied.status()).toBe(403);
    await denied.dispose();
    const invite = await publicApi<{ invitation_token: string }>(
      page,
      owner.organizationId,
      `/api/v1/organizations/${owner.organizationId}/invitations`,
      "POST",
      { email, role: "MEMBER" },
    );
    await publicApi(
      memberPage,
      memberOrg,
      `/api/v1/invitations/${invite.invitation_token}/accept`,
      "POST",
    );
    await publicApi(
      page,
      owner.organizationId,
      `/api/v1/businesses/${owner.businessId}/members`,
      "POST",
      {
        user_id: requireIdentifier(profile.user.id),
        role: "VIEWER",
      },
    );
    const ownerResults = await search(page, label);
    expect(ownerResults).toContain(owner.businessName);
    expect(ownerResults).toContain(hiddenName);
    expect(ownerResults).not.toContain(outsideName);
    const outsideResults = await search(memberPage, label);
    expect(outsideResults).toContain(outsideName);
    expect(outsideResults).not.toContain(owner.businessName);
    expect(outsideResults).not.toContain(hiddenName);
    // Refresh the session's organization list after accepting the invitation.
    await memberPage.reload();
    const switcher = memberPage.getByTestId("customer-org-switcher");
    await expect(switcher).toBeVisible({ timeout: 20_000 });
    await switcher.selectOption(owner.organizationId, { timeout: 10_000 });
    const restricted = await search(memberPage, label);
    expect(restricted).toContain(owner.businessName);
    expect(restricted).not.toContain(hiddenName);
    expect(restricted).not.toContain(outsideName);
    await memberRuntime.idle();
    memberRuntime.assertHealthy();
  } finally {
    await memberContext.close().catch(() => undefined);
  }
});
