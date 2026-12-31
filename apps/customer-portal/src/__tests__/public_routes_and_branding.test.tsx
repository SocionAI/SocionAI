import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import FeaturesPage from "../app/features/page";
import PricingPage from "../app/pricing/page";
import SolutionsPage from "../app/solutions/page";
import { PublicMarketingLanding } from "../components/PublicMarketingLanding";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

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
    "data-testid"?: string;
  }) => (
    <a href={href} className={className} {...rest}>
      {children}
    </a>
  ),
}));

let root: Root | null = null;
let container: HTMLDivElement | null = null;

afterEach(() => {
  act(() => root?.unmount());
  root = null;
  container?.remove();
  container = null;
});

function renderPage(el: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  act(() => {
    root = createRoot(container!);
    root.render(<QueryClientProvider client={client}>{el}</QueryClientProvider>);
  });
  return container;
}

describe("Customer Portal public /features and /solutions routes", () => {
  it("renders /features with SocionAI capabilities, filters, and categorized integrations", () => {
    const el = renderPage(<FeaturesPage />);
    expect(el.textContent).toContain("Customer Platform Features");
    expect(el.textContent).toContain("AI Creative Studio & Multi-Provider Routing");
    expect(el.textContent).toContain("Categorized Channel, Analytics & AI Integrations");
    expect(el.textContent).toContain("Google Business Profile");
    expect(el.textContent).toContain("Business Calling & Softphone");
    expect(el.textContent).toContain("Sandbox / Limited");
  });

  it("renders /solutions with customer-only solution cards and excludes agency portfolio", () => {
    const el = renderPage(<SolutionsPage />);
    expect(el.textContent).toContain("Customer Solutions by Business Stage");
    expect(el.textContent).toContain("Solo Business Owners & Creators");
    expect(el.textContent).toContain("Multi-Location & Franchise Brands");
    expect(el.textContent).toContain("High-Velocity Marketing & Growth Teams");
    expect(el.textContent).toContain("Security-First Businesses & Enterprises");
    expect(el.textContent).not.toContain("Agency Portfolio");
    expect(el.textContent).not.toContain("Growth Agencies & Multi-Client Teams");
  });

  it("filters out E2E test plans, categorizes integrations, and labels approval demo as simulated", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/v1/plans")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "plan-starter",
                code: "STARTER_MONTHLY",
                name: "Growth Starter",
                price: "79.00",
                billing_cycle: "MONTHLY",
                trial_days: 14,
                currency: "USD",
                features: [{ feature_key: "ai.tokens.monthly", allowance: 500000 }],
                limits_payload: { max_users: 25 },
              },
              {
                id: "plan-quarterly",
                code: "SCALE_QUARTERLY",
                name: "Scale Quarterly",
                price: "39.99",
                billing_cycle: "QUARTERLY",
                trial_days: 0,
                currency: "USD",
              },
              {
                id: "plan-yearly",
                code: "SCALE_YEARLY",
                name: "Scale Annual",
                price: "899.99",
                billing_cycle: "YEARLY",
                currency: "USD",
              },
              {
                id: "plan-e2e",
                code: "E2E_PLAN_1798235489750",
                name: "E2E Growth 1798235489750",
                price: "129.00",
                billing_cycle: "MONTHLY",
                currency: "USD",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ success: true, data: {} }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const authRequests = vi.fn(
      (options?: {
        mode?: "login" | "register";
        postLoginTab?: string;
        planCode?: string;
        billingCycle?: string;
      }) => options,
    );
    const el = renderPage(<PublicMarketingLanding onOpenAuth={authRequests} />);
    await act(async () => {
      await vi.waitFor(() => expect(el.textContent).toContain("Growth Starter"));
    });

    expect(el.textContent).toContain("Growth Starter");
    expect(el.textContent).toContain("Scale Quarterly");
    expect(el.textContent).toContain("Scale Annual");
    expect(el.textContent).not.toContain("E2E Growth 1798235489750");
    expect(el.querySelectorAll('[data-testid^="subscribe-plan-"]')).toHaveLength(3);
    expect(el.textContent).toContain("Social Publishing");
    expect(el.textContent).toContain("Analytics & Reporting");
    expect(el.textContent).toContain("Simulate Approve & Queue");
    expect(el.textContent).not.toContain("SOC2-Ready Audit Trail");

    const annualPlanButton = el.querySelector<HTMLButtonElement>(
      '[data-testid="subscribe-plan-SCALE_YEARLY"]',
    );
    expect(annualPlanButton?.textContent).toBe("Choose plan");
    expect(annualPlanButton?.parentElement?.textContent).not.toContain("free trial");
    await act(async () => {
      annualPlanButton?.click();
    });
    expect(authRequests).toHaveBeenLastCalledWith(
      expect.objectContaining({
        planCode: "SCALE_YEARLY",
        billingCycle: "YEARLY",
      }),
    );

    const projectionButton = el.querySelector<HTMLButtonElement>(
      '[data-testid="billing-cycle-yearly"]',
    );
    await act(async () => {
      projectionButton?.click();
    });
    expect(el.textContent).toContain("12-month cost projection: $159.96/yr");
    expect(el.textContent).toContain("12-month cost projection: $899.99/yr");

    const brandColumn = el.querySelector("footer > div > div");
    expect(brandColumn).not.toBeNull();
    expect(brandColumn?.querySelector("p.font-bold")).toBeNull();
    expect(brandColumn?.textContent).toContain("Social Media Marketing AI");
    expect(brandColumn?.textContent).toContain(
      "AI marketing, social publishing, business profiles, CRM, and analytics for growing businesses.",
    );

    vi.unstubAllGlobals();
  });

  it("renders /pricing ErrorState with working Retry, billing toggle aria-pressed, and exact plan checkout links", async () => {
    let attempts = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/v1/plans")) {
        attempts += 1;
        if (attempts === 1) {
          return new Response(JSON.stringify({ success: false, error: { message: "Catalog unavailable" } }), {
            status: 503,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "plan-starter",
                code: "STARTER_MONTHLY",
                name: "Growth Starter",
                price: "79.00",
                billing_cycle: "MONTHLY",
                trial_days: 14,
                currency: "USD",
                features: [{ feature_key: "ai.tokens.monthly", allowance: 500000 }],
                limits_payload: { max_users: 25 },
              },
              {
                id: "plan-pro",
                code: "AGENCY_MONTHLY",
                name: "Business Growth Pro",
                price: "249.00",
                billing_cycle: "MONTHLY",
                trial_days: 14,
                currency: "USD",
                features: [{ feature_key: "ai.tokens.monthly", allowance: 3000000 }],
                limits_payload: { max_users: 25 },
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ success: true, data: {} }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const el = renderPage(<PricingPage />);
    expect(el.querySelector('[data-testid="pricing-loading-skeleton"]')).not.toBeNull();

    await act(async () => {
      await vi.waitFor(() => expect(el.querySelector('[data-testid="error-state"]')).not.toBeNull());
    });
    expect(el.textContent).toContain("Unable to load live pricing catalog");

    const retryBtn = el.querySelector<HTMLButtonElement>('[data-testid="error-state-retry"]');
    await act(async () => {
      retryBtn?.click();
      await vi.waitFor(() => expect(el.textContent).toContain("Growth Starter"));
    });

    expect(attempts).toBe(2);
    expect(el.textContent).toContain("Business Growth Pro");
    expect(el.textContent).toContain("Tenant Data Isolation & Encrypted Vault");
    expect(el.querySelector('[data-testid="pricing-subscribe-STARTER_MONTHLY"]')?.getAttribute("href")).toBe(
      "/?tab=billing&plan=STARTER_MONTHLY&cycle=MONTHLY",
    );
    expect(el.querySelector('[data-testid="pricing-subscribe-AGENCY_MONTHLY"]')?.getAttribute("href")).toBe(
      "/?tab=billing&plan=AGENCY_MONTHLY&cycle=MONTHLY",
    );
    expect(el.querySelector('[data-testid="pricing-enterprise-contact"]')?.getAttribute("href")).toBe("/contact");

    const monthlyBtn = el.querySelector<HTMLButtonElement>('[data-testid="pricing-cycle-monthly"]');
    const yearlyBtn = el.querySelector<HTMLButtonElement>('[data-testid="pricing-cycle-yearly"]');
    expect(monthlyBtn?.getAttribute("aria-pressed")).toBe("true");
    expect(yearlyBtn?.getAttribute("aria-pressed")).toBe("false");

    await act(async () => {
      yearlyBtn?.click();
    });
    expect(yearlyBtn?.getAttribute("aria-pressed")).toBe("true");
    expect(el.textContent).toContain("12-month cost projection");
    vi.unstubAllGlobals();
  });
});
