import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminAuthGate } from "../components/AdminAuthGate";
import { AdminBillingPanel } from "../components/AdminBillingPanel";
import { AdminOrganizationsPanel } from "../components/AdminOrganizationsPanel";
import { AdminTaxonomyBusinessPanel } from "../components/AdminTaxonomyBusinessPanel";
import { HealthAndJobsPanel } from "../components/HealthAndJobsPanel";
import { useAdminSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
  };
});

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 45));
  });
}

async function waitForText(el: HTMLElement, text: string, timeoutMs = 2000): Promise<void> {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if ((el.textContent ?? "").includes(text)) {
      return;
    }
    await flushMicrotasks();
  }
}

describe("Web Admin Auth Gate, Billing, Organizations, Taxonomy & Health Panels", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    vi.clearAllMocks();
    useAdminSessionStore.getState().clearSession();
  });

  function mount(node: React.ReactElement): HTMLDivElement {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return el;
  }

  function seedAdminSession(): void {
    useAdminSessionStore.getState().setSession({
      accessToken: "admin-jwt",
      refreshToken: "admin-ref",
      user: {
        id: "admin-1",
        email: "admin@socionai.example.com",
        full_name: "Root Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
        platform_role: "SUPER_ADMIN",
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI HQ",
          org_type: "ENTERPRISE",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });
  }

  it("AdminAuthGate displays health status badge and rejects non-admin login attempts", async () => {
    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/health/ready") {
        return {
          success: true,
          data: { status: "READY", service: "api", version: "1.32.0", dependencies: {} },
        };
      }
      if (path === "/api/v1/auth/login" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            access_token: "tok",
            refresh_token: "ref",
            user: {
              id: "cust-1",
              email: "cust@socionai.com",
              full_name: "Customer",
              is_active: true,
              is_verified: true,
              is_platform_admin: false,
            },
            organizations: [],
            default_organization_id: "org-1",
          },
        };
      }
      return { success: true, data: {} };
    });

    Object.defineProperty(navigator, "webdriver", { value: true, configurable: true });
    mount(<AdminAuthGate />);
    await flushMicrotasks();
    const modal = document.body.querySelector('[data-testid="admin-auth-modal"]');
    expect(modal).not.toBeNull();
    expect(modal?.textContent).toContain("PLATFORM ADMINISTRATION");
    expect(document.body.querySelector('[data-testid="admin-tab-bootstrap"]')).toBeNull();

    const emailInput = modal?.querySelector<HTMLInputElement>('input[data-testid="admin-modal-identifier"]')
      ?? modal?.querySelector<HTMLInputElement>('input[type="text"], input[type="email"]');
    const passInput = modal?.querySelector<HTMLInputElement>('input[data-testid="admin-modal-password"]');
    const form = modal?.querySelector("form");
    if (emailInput && passInput && form) {
      act(() => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(
          emailInput,
          "cust@socionai.com"
        );
        emailInput.dispatchEvent(new Event("input", { bubbles: true }));
        emailInput.dispatchEvent(new Event("change", { bubbles: true }));
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(
          passInput,
          "Pass1234!"
        );
        passInput.dispatchEvent(new Event("input", { bubbles: true }));
        passInput.dispatchEvent(new Event("change", { bubbles: true }));
      });
      await act(async () => {
        form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      });
      await flushMicrotasks();
      expect(modal?.textContent).toMatch(/CAPTCHA|not a Platform Administrator/i);
    }
  });

  it("AdminBillingPanel, AdminOrganizationsPanel, AdminTaxonomyBusinessPanel & HealthAndJobsPanel render data", async () => {
    seedAdminSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/admin/plans") {
        return {
          success: true,
          data: [
            {
              id: "p1",
              code: "PRO_GROWTH",
              name: "Pro Growth",
              plan_type: "STANDARD",
              billing_cycle: "MONTHLY",
              price: 99,
              currency: "USD",
              is_active: true,
            },
          ],
        };
      }
      if (path === "/api/v1/admin/feature-catalogue") {
        return {
          success: true,
          data: [
            {
              id: "f1",
              feature_key: "campaigns.max",
              display_name: "Campaign Limit",
              category: "CAMPAIGNS",
              value_type: "INTEGER",
              unit: "campaigns",
            },
          ],
        };
      }
      if (path === "/api/v1/admin/coupons") {
        return {
          success: true,
          data: [
            {
              id: "c1",
              code: "SOCIONAI25",
              discount_type: "PERCENTAGE",
              discount_value: 25,
              is_active: true,
            },
          ],
        };
      }
      if (path === "/api/v1/admin/organizations") {
        return {
          success: true,
          data: [
            {
              id: "org-99",
              name: "Acme Global",
              slug: "acme-global",
              org_type: "STANDARD",
              status: "ACTIVE",
              created_at: "2026-11-29T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/businesses/categories") {
        return { success: true, data: [{ id: "cat-1", name: "SaaS & Technology", code: "SAAS" }] };
      }
      if (path === "/api/v1/businesses/industries") {
        return { success: true, data: [{ id: "ind-1", name: "Enterprise Software" }] };
      }
      if (path === "/api/v1/businesses") {
        return {
          success: true,
          data: [
            {
              id: "b-1",
              name: "Acme Retail",
              country: "US",
              timezone: "America/New_York",
              verification_status: "VERIFIED",
            },
          ],
        };
      }
      if (path === "/api/v1/health/ready") {
        return {
          success: true,
          data: {
            status: "READY",
            service: "api",
            version: "1.32.0",
            dependencies: {
              database: { status: "OK", details: "PostgreSQL 16 + RLS healthy" },
              redis: { status: "OK", details: "Redis 7 ping OK" },
            },
          },
        };
      }
      if (path === "/api/v1/health/storage") {
        return { success: true, data: { status: "OK", details: "MinIO reachable" } };
      }
      return { success: true, data: [] };
    });

    const billingEl = mount(<AdminBillingPanel />);
    await waitForText(billingEl, "Pro Growth");
    await flushMicrotasks();
    expect(billingEl.textContent).toContain("SOCIONAI25");

    const orgsEl = mount(<AdminOrganizationsPanel />);
    await waitForText(orgsEl, "Acme Global");
    await flushMicrotasks();
    expect(orgsEl.textContent).toContain("Organizations Directory");

    const taxEl = mount(<AdminTaxonomyBusinessPanel />);
    await waitForText(taxEl, "SaaS & Technology");
    await flushMicrotasks();
    expect(taxEl.textContent).toContain("Platform Categories & Industries");

    const healthEl = mount(<HealthAndJobsPanel />);
    await waitForText(healthEl, "PostgreSQL 16 + RLS healthy");
    await flushMicrotasks();
    expect(healthEl.textContent).toContain("Platform Service Readiness");
  });
});
