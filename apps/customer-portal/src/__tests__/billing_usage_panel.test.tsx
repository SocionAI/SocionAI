import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BillingUsagePanel } from "../components/BillingUsagePanel";
import { useCustomerSessionStore } from "../store/session";

const mockApiRequest = vi.fn();

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(...args),
  };
});

let root: Root | null = null;
let container: HTMLDivElement | null = null;

function mount(element: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  act(() => {
    root = createRoot(container!);
    root.render(<QueryClientProvider client={client}>{element}</QueryClientProvider>);
  });
  return container;
}

async function flushMicrotasks(): Promise<void> {
  for (let i = 0; i < 6; i++) {
    await act(async () => {
      await new Promise((r) => setTimeout(r, 15));
    });
  }
}

function seedSession(role: "OWNER" | "MEMBER" = "OWNER"): void {
  useCustomerSessionStore.setState({
    accessToken: "test-token",
    user: {
      id: "user-1",
      email: "owner@acme.com",
      full_name: "Alex Owner",
      is_active: true,
      is_verified: true,
      is_platform_admin: false,
    },
    activeOrgId: "org-1",
    organizations: [
      {
        organization_id: "org-1",
        organization_name: "Acme Growth Co",
        org_type: "CUSTOMER",
        role,
        status: "ACTIVE",
      },
    ],
  });
}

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
  mockApiRequest.mockReset();
  window.history.replaceState({}, "", "/");
});

describe("BillingUsagePanel", () => {
  it("renders ErrorState on plans failure, recovers on Retry, and enforces ConfirmDialog on cancel", async () => {
    seedSession("OWNER");
    window.history.replaceState({}, "", "/dashboard?plan=AGENCY_MONTHLY");

    let failPlans = true;
    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/plans") {
        if (failPlans) throw new Error("Plans unavailable");
        return {
          success: true,
          data: [
            {
              id: "plan-1",
              code: "AGENCY_MONTHLY",
              name: "Business Growth Pro",
              plan_type: "AGENCY",
              billing_cycle: "MONTHLY",
              price: "249.00",
              currency: "USD",
              trial_days: 14,
              description: "Advanced multi-location business growth tier.",
            },
          ],
        };
      }
      if (path === "/api/v1/subscriptions/current") {
        return {
          success: true,
          data: {
            id: "sub-1",
            plan_code: "STARTER_MONTHLY",
            plan_name: "Growth Starter",
            status: "ACTIVE",
            unit_price: "79.00",
            currency: "USD",
            billing_cycle: "MONTHLY",
            cancel_at_period_end: false,
          },
        };
      }
      if (path === "/api/v1/usage/summary") {
        return { success: true, data: { items: [] } };
      }
      if (path === "/api/v1/billing/profile") {
        return {
          success: true,
          data: { legal_name: "Acme Growth LLC", billing_email: "ap@acme.com" },
        };
      }
      if (path === "/api/v1/invoices") {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/subscriptions/cancel" && opts?.method === "POST") {
        return { success: true, data: { cancel_at_period_end: true } };
      }
      return { success: true, data: {} };
    });

    const el = mount(<BillingUsagePanel />);
    await flushMicrotasks();
    expect(el.textContent).toContain("Unable to load plans");

    failPlans = false;
    const retryBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Retry"),
    );
    await act(async () => {
      retryBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await flushMicrotasks();

    const preselectedCard = el.querySelector('[data-testid="plan-card-AGENCY_MONTHLY"]');
    expect(preselectedCard?.getAttribute("data-selected")).toBe("true");
    expect(el.textContent).toContain("Business Growth Pro");

    // Clicking Cancel at Period End opens ConfirmDialog rather than calling API immediately
    const cancelBtn = el.querySelector('[data-testid="cancel-sub-btn"]');
    act(() => {
      cancelBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(mockApiRequest).not.toHaveBeenCalledWith(
      "/api/v1/subscriptions/cancel",
      expect.anything(),
    );
    expect(document.body.textContent).toContain("Schedule Subscription Cancellation?");
  });

  it("hides billing mutation controls for non-admin MEMBER role", async () => {
    seedSession("MEMBER");
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/plans") {
        return {
          success: true,
          data: [
            {
              id: "plan-1",
              code: "STARTER_MONTHLY",
              name: "Growth Starter",
              plan_type: "STARTER",
              billing_cycle: "MONTHLY",
              price: "79.00",
              currency: "USD",
              trial_days: 14,
              description: "Starter tier",
            },
          ],
        };
      }
      if (path === "/api/v1/subscriptions/current") {
        return {
          success: true,
          data: {
            id: "sub-1",
            plan_code: "STARTER_MONTHLY",
            plan_name: "Growth Starter",
            status: "ACTIVE",
            unit_price: "79.00",
            currency: "USD",
            billing_cycle: "MONTHLY",
            cancel_at_period_end: false,
          },
        };
      }
      return { success: true, data: path === "/api/v1/usage/summary" ? { items: [] } : [] };
    });

    const el = mount(<BillingUsagePanel />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="subscribe-plan-STARTER_MONTHLY"]')).toBeNull();
    expect(el.querySelector('[data-testid="cancel-sub-btn"]')).toBeNull();
    expect(el.querySelector('[data-testid="save-billing-profile-submit"]')).toBeNull();
  });
});
