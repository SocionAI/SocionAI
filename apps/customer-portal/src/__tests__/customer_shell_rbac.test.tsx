import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CustomerPortalShell } from "../components/CustomerPortalShell";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let currentSessionPayload = {
  user: {
    id: "user-1",
    email: "user@socion.ai",
    full_name: "Test User",
    is_verified: true,
    is_active: true,
    is_platform_admin: false,
  },
  organizations: [
    {
      organization_id: "org-1",
      organization_name: "Test Org",
      org_type: "CUSTOMER",
      role: "OWNER",
      status: "ACTIVE",
    },
  ],
};

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    restoreCookieSessionProfile: async () => currentSessionPayload,
  };
});

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    className,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    className?: string;
    [key: string]: unknown;
  }) => (
    <a href={href} className={className} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
}));

vi.mock("@/components/CustomerDashboardPanel", () => ({
  CustomerDashboardPanel: () => <div data-testid="mock-customer-dashboard">Customer Dashboard</div>,
}));

let container: HTMLDivElement | null = null;
let root: Root | null = null;

async function mountShell(): Promise<HTMLDivElement> {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  await act(async () => {
    root?.render(
      <QueryClientProvider client={client}>
        <CustomerPortalShell initialTab="dashboard" />
      </QueryClientProvider>,
    );
  });
  await act(async () => {
    await vi.waitFor(() => {
      const session = useCustomerSessionStore.getState();
      expect(session.hydrated).toBe(true);
      expect(session.organizations).toEqual(currentSessionPayload.organizations);
    });
  });
  return container;
}

function expandNavGroup(host: HTMLDivElement, label: string): void {
  const btn = Array.from(host.querySelectorAll("button")).find(
    (b) => b.textContent?.trim() === label,
  );
  if (btn) {
    act(() => {
      btn.click();
    });
  }
}

function unmountShell(): void {
  if (root) {
    act(() => {
      root?.unmount();
    });
  }
  if (container && container.parentNode) {
    container.parentNode.removeChild(container);
  }
  root = null;
  container = null;
}

afterEach(() => {
  unmountShell();
  window.history.replaceState(null, "", "/");
});

function setRoleAndOrgType(
  role: "OWNER" | "ADMIN" | "MEMBER" | "COLLABORATOR" | "VIEWER",
  orgType: "CUSTOMER" | "AGENCY",
) {
  currentSessionPayload = {
    user: {
      id: "user-1",
      email: "user@socion.ai",
      full_name: "Test User",
      is_verified: true,
      is_active: true,
      is_platform_admin: false,
    },
    organizations: [
      {
        organization_id: "org-1",
        organization_name: "Test Org",
        org_type: orgType,
        role,
        status: "ACTIVE",
      },
    ],
  };
  useCustomerSessionStore.getState().clearSession();
}

describe("CustomerPortalShell role and org-type navigation", () => {
  it("keeps the Agency Portfolio out of the Customer shell for both organization types", async () => {
    setRoleAndOrgType("OWNER", "CUSTOMER");
    const custHost = await mountShell();
    expect(custHost.textContent).not.toContain("Agency View");
    expect(custHost.textContent).not.toContain("Agency Portfolio");
    expandNavGroup(custHost, "Account");
    expect(custHost.textContent).toContain("Setup & Settings");
    expect(custHost.textContent).toContain("White-Label & Domain");

    unmountShell();
    setRoleAndOrgType("OWNER", "AGENCY");
    const agencyHost = await mountShell();
    expect(agencyHost.textContent).not.toContain("Agency Portfolio");
    expect(agencyHost.textContent).toContain("Customer Dashboard");
    await act(async () => {
      window.history.pushState(null, "", "/?tab=agency");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(agencyHost.textContent).toContain("Workspace access unavailable");
  });

  it("does not mount restricted sections from a saved link or expose them in the account menu", async () => {
    window.history.replaceState(null, "", "/?tab=setup");
    setRoleAndOrgType("VIEWER", "CUSTOMER");
    const host = await mountShell();
    expect(host.textContent).toContain("Workspace access unavailable");
    const userMenu = host.querySelector<HTMLButtonElement>('[data-testid="customer-user-menu-trigger"]');
    expect(userMenu).not.toBeNull();
    await act(async () => userMenu?.click());
    expect(host.textContent).not.toContain("Setup & Settings");
  });

  it("enforces role-based tab visibility for VIEWER and COLLABORATOR vs ADMIN", async () => {
    setRoleAndOrgType("VIEWER", "CUSTOMER");
    const viewerHost = await mountShell();
    expandNavGroup(viewerHost, "Account");
    expandNavGroup(viewerHost, "Workspace");
    expect(viewerHost.textContent).toContain("Dashboard");
    expect(viewerHost.textContent).toContain("Subscription & Billing");
    expect(viewerHost.textContent).not.toContain("Setup & Settings");
    expect(viewerHost.textContent).not.toContain("Workspace & Team");
    expect(viewerHost.textContent).not.toContain("White-Label & Domain");
    expect(viewerHost.querySelector('[data-testid="customer-nav-support"]')).toBeNull();

    unmountShell();
    setRoleAndOrgType("COLLABORATOR", "CUSTOMER");
    const collabHost = await mountShell();
    expandNavGroup(collabHost, "Account");
    expect(collabHost.textContent).not.toContain("Subscription & Billing");
    expect(collabHost.textContent).not.toContain("Setup & Settings");
    expect(collabHost.textContent).not.toContain("White-Label & Domain");
    expect(collabHost.querySelector('[data-testid="customer-nav-support"]')).not.toBeNull();
  });
});
