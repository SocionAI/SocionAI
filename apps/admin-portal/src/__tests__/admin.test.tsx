import { beforeEach, describe, expect, it } from "vitest";
import { useAdminSessionStore } from "@/store/session";

describe("Admin Session Store", () => {
  beforeEach(() => {
    if (typeof window !== "undefined") {
      window.localStorage.clear();
    }
    useAdminSessionStore.getState().clearSession();
  });

  it("keeps admin credentials in cookies and clears client session state", () => {
    useAdminSessionStore.getState().setSession({
      accessToken: "admin-jwt",
      refreshToken: "admin-refresh",
      user: {
        id: "u-1",
        email: "admin@socionai.local",
        full_name: "Root Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Platform HQ",
          org_type: "ENTERPRISE",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });

    const state = useAdminSessionStore.getState();
    expect(state.accessToken).toBeNull();
    expect(state.refreshToken).toBeNull();
    expect(window.localStorage.getItem("socionai_admin_session")).toBe(
      JSON.stringify({ activeOrgId: "org-1" }),
    );
    expect(window.localStorage.getItem("socionai_admin_session")).toBeNull();
    expect(state.user?.is_platform_admin).toBe(true);
    expect(state.activeOrgId).toBe("org-1");

    state.clearSession();
    expect(useAdminSessionStore.getState().accessToken).toBeNull();
  });
});
