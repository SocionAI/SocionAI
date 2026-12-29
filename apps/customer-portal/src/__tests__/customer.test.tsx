import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GoogleBusinessPanel } from "@/components/GoogleBusinessPanel";
import { LinkedInSocialPanel } from "@/components/LinkedInSocialPanel";
import { MetaSocialPanel } from "@/components/MetaSocialPanel";
import { XSocialPanel } from "@/components/XSocialPanel";
import { useCustomerSessionStore } from "@/store/session";

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: vi.fn(async (path: string) => {
      if (path.includes("/google-business-profile/status")) {
        return {
          success: true,
          data: {
            provider_key: "google_business_profile",
            sandbox_mode_active: true,
            approved_qpm_limit: 300,
            connected_accounts_count: 1,
            discovered_locations_count: 1,
            verified_locations_count: 1,
            mapped_locations_count: 0,
            unreplied_reviews_count: 1,
            scheduled_posts_count: 0,
            connections: [],
            api_limitations: [],
          },
        };
      }
      if (path.includes("/google-business-profile/locations")) {
        return {
          success: true,
          data: [
            {
              id: "gbp-loc-1",
              organization_id: "org-alpha",
              connection_id: "conn-1",
              gbp_account_id: "acct-1",
              google_location_name: "locations/gbp-hq-1",
              title: "SocionAI Midtown Flagship",
              primary_phone: "+1-212-555-0140",
              verification_status: "VERIFIED",
              voice_of_merchant_state: "COMPLIANT",
              is_verified: true,
              is_suspended: false,
              can_modify_info: true,
              can_reply_reviews: true,
              can_publish_posts: true,
              has_pending_edits: false,
              active_mapping: null,
            },
          ],
        };
      }
      return { success: true, data: [] };
    }),
  };
});

describe("Customer Portal Session Store & GBP Panel", () => {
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

  it("renders GoogleBusinessPanel with SocionAI command center and verified locations", async () => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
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
      ],
      activeOrgId: "org-alpha",
    });

    const container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const root = createRoot(container);

    await act(async () => {
      root.render(
        <QueryClientProvider client={qc}>
          <GoogleBusinessPanel />
        </QueryClientProvider>
      );
    });

    await act(async () => {
      await new Promise((r) => setTimeout(r, 30));
    });

    expect(container.textContent).toContain("Google Business Profile Command Center");
    expect(container.textContent).toContain("SocionAI Midtown Flagship");
    expect(container.textContent).toContain("Q&A API was discontinued Nov 3, 2025");

    await act(async () => {
      root.unmount();
    });
    container.remove();
  });

  it("renders MetaSocialPanel with Facebook/Instagram overview and composer controls", async () => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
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
      ],
      activeOrgId: "org-alpha",
    });

    const container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const root = createRoot(container);

    await act(async () => {
      root.render(
        <QueryClientProvider client={qc}>
          <MetaSocialPanel />
        </QueryClientProvider>
      );
    });

    await act(async () => {
      await new Promise((r) => setTimeout(r, 30));
    });

    expect(container.textContent).toContain("Meta (Facebook Pages & Instagram Professional)");
    expect(container.textContent).toContain("Meta Social Post Composer");
    expect(container.textContent).toContain("Comments Moderation (Manual Only)");

    await act(async () => {
      root.unmount();
    });
    container.remove();
  });

  it("renders LinkedInSocialPanel with OAuth profile selector, post formats, and moderation", async () => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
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
      ],
      activeOrgId: "org-alpha",
    });

    const container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const root = createRoot(container);

    await act(async () => {
      root.render(
        <QueryClientProvider client={qc}>
          <LinkedInSocialPanel />
        </QueryClientProvider>
      );
    });

    await act(async () => {
      await new Promise((r) => setTimeout(r, 30));
    });

    expect(container.textContent).toContain("LinkedIn Professional & Organization Command Center");
    expect(container.textContent).toContain("LinkedIn Post Composer & SocionAI Scheduler");
    expect(container.textContent).toContain("Comments & Manual Moderation");

    await act(async () => {
      root.unmount();
    });
    container.remove();
  });

  it("renders XSocialPanel with BYOK toggle, 30m sync policy, thread composer, and manual moderation", async () => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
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
      ],
      activeOrgId: "org-alpha",
    });

    const container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const root = createRoot(container);

    await act(async () => {
      root.render(
        <QueryClientProvider client={qc}>
          <XSocialPanel />
        </QueryClientProvider>
      );
    });

    await act(async () => {
      await new Promise((r) => setTimeout(r, 30));
    });

    expect(container.textContent).toContain("X (Twitter) API v2 Command Center");
    expect(container.textContent).toContain("Use Tenant Bring-Your-Own-Key (BYOK)");
    expect(container.textContent).toContain("Compose X Post / Thread (Native v2 Media Upload)");
    expect(container.textContent).toContain("Mentions Inbox & Manual Engagement");

    await act(async () => {
      root.unmount();
    });
    container.remove();
  });
});
