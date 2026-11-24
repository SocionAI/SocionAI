import { beforeEach, describe, expect, it } from "vitest";
import { useCustomerSessionStore } from "@/store/session";

describe("Customer Portal Session Store", () => {
  beforeEach(() => {
    if (typeof window !== "undefined") {
      window.localStorage.clear();
    }
    useCustomerSessionStore.getState().clearSession();
  });

  it("manages multi-tenant active organization switching cleanly", () => {
    useCustomerSessionStore.getState().setSession({
      accessToken: "cust-jwt",
      refreshToken: "cust-refresh",
      user: {
        id: "u-cust",
        email: "owner@acme.com",
        full_name: "Acme Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-alpha",
          organization_name: "Alpha Retail",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
        {
          organization_id: "org-beta",
          organization_name: "Beta Agency",
          org_type: "AGENCY",
          role: "ADMIN",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-alpha",
    });

    expect(useCustomerSessionStore.getState().activeOrgId).toBe("org-alpha");
    useCustomerSessionStore.getState().setActiveOrgId("org-beta");
    expect(useCustomerSessionStore.getState().activeOrgId).toBe("org-beta");

    useCustomerSessionStore.getState().clearSession();
    expect(useCustomerSessionStore.getState().organizations).toHaveLength(0);
  });
});
