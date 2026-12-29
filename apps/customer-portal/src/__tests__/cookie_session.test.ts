import { describe, expect, it, vi } from "vitest";
import { browserSessionContract } from "../../../../tests/unit/browser-session-contract";
import { useCustomerSessionStore } from "@/store/session";

browserSessionContract({
  storageKey: "socionai_customer_session",
  store: useCustomerSessionStore,
  platformAdmin: false,
});

describe("legacy session storage key fallback", () => {
  it("migrates the organization preference from socionai_customer_session", async () => {
    window.localStorage.clear();
    window.localStorage.setItem(
      "socionai_customer_session",
      JSON.stringify({ activeOrgId: "org-b" }),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            data: {
              user: {
                id: "verified-user",
                email: "verified@example.test",
                full_name: "Verified User",
                is_active: true,
                is_verified: true,
                is_platform_admin: false,
              },
              organizations: [
                {
                  organization_id: "org-a",
                  organization_name: "Organization A",
                  org_type: "STANDARD",
                  role: "OWNER",
                  status: "ACTIVE",
                },
                {
                  organization_id: "org-b",
                  organization_name: "Organization B",
                  org_type: "STANDARD",
                  role: "ADMIN",
                  status: "ACTIVE",
                },
              ],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    await useCustomerSessionStore.getState().hydrateFromStorage();
    expect(useCustomerSessionStore.getState().activeOrgId).toBe("org-b");
    expect(window.localStorage.getItem("socionai_customer_session")).toBe(
      JSON.stringify({ activeOrgId: "org-b" }),
    );
    expect(window.localStorage.getItem("socionai_customer_session")).toBeNull();
    vi.unstubAllGlobals();
    useCustomerSessionStore.getState().clearSession();
    window.localStorage.clear();
  });
});
