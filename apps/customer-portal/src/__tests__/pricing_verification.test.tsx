import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import PricingPage from "../app/pricing/page";
import { BillingUsagePanel } from "../components/BillingUsagePanel";
import { useCustomerSessionStore } from "../store/session";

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
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("WEB-014 Pricing & Subscription Verification", () => {
  it("displays exact backend monthly prices, 12x projection, grace-period wording, Enterprise contract terms, and MONTHLY checkout links", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "p-starter",
                code: "STARTER_MONTHLY",
                name: "Growth Starter",
                price: "79.00",
                billing_cycle: "MONTHLY",
                trial_days: 15,
                currency: "USD",
                features: [
                  { feature_key: "ai.tokens.monthly", allowance: 500000 },
                  { feature_key: "business.count", allowance: 5 },
                  { feature_key: "integration.connections.max", allowance: 10 },
                ],
                limits_payload: { max_users: 25 },
              },
              {
                id: "p-pro",
                code: "AGENCY_MONTHLY",
                name: "Business Growth Pro",
                description: "Advanced multi-location business, marketing and team growth tier.",
                price: "249.00",
                billing_cycle: "MONTHLY",
                trial_days: 15,
                currency: "USD",
                features: [
                  { feature_key: "ai.tokens.monthly", allowance: 3000000 },
                  { feature_key: "business.count", allowance: 25 },
                  { feature_key: "branch.count", allowance: 100 },
                  { feature_key: "integration.connections.max", allowance: 50 },
                ],
                limits_payload: { max_users: 25 },
              },
              {
                id: "p-quarterly",
                code: "SCALE_QUARTERLY",
                name: "Scale Quarterly",
                price: "39.99",
                billing_cycle: "QUARTERLY",
                trial_days: 0,
                currency: "USD",
              },
              {
                id: "p-yearly",
                code: "SCALE_YEARLY",
                name: "Scale Annual",
                price: "899.99",
                billing_cycle: "YEARLY",
                currency: "USD",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    container = document.createElement("div");
    document.body.appendChild(container);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    act(() => {
      root = createRoot(container!);
      root.render(
        <QueryClientProvider client={client}>
          <PricingPage />
        </QueryClientProvider>,
      );
    });

    await act(async () => {
      await vi.waitFor(() => expect(container!.textContent).toContain("Growth Starter"));
    });

    expect(container!.textContent).toContain("Growth Starter");
    expect(container!.textContent).toContain("Business Growth Pro");
    expect(container!.textContent).toContain("Scale Quarterly");
    expect(container!.textContent).toContain("Scale Annual");
    expect(container!.querySelectorAll('[data-testid^="pricing-subscribe-"]')).toHaveLength(4);
    expect(container!.textContent).toContain("Advanced multi-location business, marketing and team growth tier.");
    expect(container!.textContent).not.toContain("Partner Agency");
    expect(container!.textContent).not.toContain("Multi-client agency");
    expect(container!.textContent).not.toContain("client orgs");
    expect(container!.textContent).toContain("Branches / Locations");
    expect(container!.textContent).toContain("Up to 100");
    expect(container!.textContent).toContain("Up to 50");
    expect(container!.textContent).toContain("$79");
    expect(container!.textContent).toContain("$249");
    expect(container!.textContent).not.toContain("$63");
    expect(container!.textContent).not.toContain("$758");
    expect(container!.textContent).not.toContain("$2,390");
    expect(container!.textContent).not.toContain("grace/pro-rata review window");
    expect(container!.textContent).toContain("7-day read-only grace period applies after a failed renewal payment");
    expect(container!.textContent).toContain("3,000,000 tokens/mo");
    expect(container!.textContent).toContain("Negotiated (Subject to Contract)");
    expect(container!.textContent).toContain("Subject to contract & Sales confirmation");
    expect(container!.querySelector('[data-testid="pricing-enterprise-contact"]')?.getAttribute("href")).toBe("/contact");

    const starterLink = container!.querySelector('[data-testid="pricing-subscribe-STARTER_MONTHLY"]');
    expect(starterLink?.getAttribute("href")).toBe("/?tab=billing&plan=STARTER_MONTHLY&cycle=MONTHLY");
    const proLink = container!.querySelector('[data-testid="pricing-subscribe-AGENCY_MONTHLY"]');
    expect(proLink?.getAttribute("href")).toBe("/?tab=billing&plan=AGENCY_MONTHLY&cycle=MONTHLY");
    expect(
      container!.querySelector('[data-testid="pricing-subscribe-SCALE_QUARTERLY"]')?.getAttribute("href"),
    ).toBe("/?tab=billing&plan=SCALE_QUARTERLY&cycle=QUARTERLY");
    expect(
      container!.querySelector('[data-testid="pricing-subscribe-SCALE_YEARLY"]')?.getAttribute("href"),
    ).toBe("/?tab=billing&plan=SCALE_YEARLY&cycle=YEARLY");

    const yearlyBtn = container!.querySelector<HTMLButtonElement>('[data-testid="pricing-cycle-yearly"]');
    act(() => {
      yearlyBtn?.click();
    });
    expect(container!.textContent).toContain("12-month cost projection: $948/yr");
    expect(container!.textContent).toContain("12-month cost projection: $2,988/yr");
    expect(container!.textContent).toContain("12-month cost projection: $159.96/yr");
    expect(container!.textContent).toContain("12-month cost projection: $899.99/yr");
    expect(starterLink?.getAttribute("href")).toBe("/?tab=billing&plan=STARTER_MONTHLY&cycle=MONTHLY");
  });

  it("keeps an empty public catalog honest without invented subscription plans", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({ success: true, data: [], meta: { total: 0 } }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    container = document.createElement("div");
    document.body.appendChild(container);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    act(() => {
      root = createRoot(container!);
      root.render(
        <QueryClientProvider client={client}>
          <PricingPage />
        </QueryClientProvider>,
      );
    });

    await act(async () => {
      await vi.waitFor(() =>
        expect(container!.textContent).toContain("No public plans published"),
      );
    });

    expect(container!.querySelectorAll('[data-testid^="pricing-subscribe-"]')).toHaveLength(0);
    expect(container!.querySelector('[data-testid="pricing-comparison-table"]')).toBeNull();
    expect(container!.querySelector('[data-testid="pricing-enterprise-contact"]')).not.toBeNull();
    expect(container!.textContent).not.toContain("Starter");
    expect(container!.textContent).not.toContain("15-day embedded trial");
  });

  it("preselects ?plan= in BillingUsagePanel and submits exact MONTHLY checkout payload with window.location.origin redirects", async () => {
    window.history.replaceState(null, "", "/?tab=billing&plan=STARTER_MONTHLY&cycle=MONTHLY");
    useCustomerSessionStore.setState({
      hydrated: true,
      accessToken: "tok-1",
      activeOrgId: "org-1",
      user: {
        id: "u-1",
        email: "owner@socionai.com",
        full_name: "Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        { organization_id: "org-1", organization_name: "Org", org_type: "STANDARD", role: "OWNER", status: "ACTIVE" },
      ],
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/v1/plans")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "p-starter",
                code: "STARTER_MONTHLY",
                name: "Growth Starter",
                plan_type: "STANDARD",
                billing_cycle: "MONTHLY",
                price: "79.00",
                currency: "USD",
                trial_days: 15,
                description: "Starter plan",
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/billing/checkout/preview") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              plan_code: "STARTER_MONTHLY",
              plan_name: "Growth Starter",
              billing_cycle: "MONTHLY",
              duration_months: 1,
              currency: "USD",
              original_price: "79.00",
              promo_eligible: true,
              promo_discount_percent: 80,
              discount_amount: "63.20",
              first_month_discounted_price: "15.80",
              tax_rate_percent: "18.0",
              tax_amount: "2.84",
              first_month_payable_amount: "18.64",
              subsequent_monthly_price: "79.00",
              recurring_payment_amount: "93.22",
              next_billing_date: "2027-02-01T00:00:00Z",
              trial_eligible: true,
              trial_duration_days: 15,
              trial_rule_summary: "15-day trial starts inside Month 1 only after checkout confirmation.",
              trial_block_reasons: [],
              payment_methods: [
                { method_code: "CARD", available: true },
                { method_code: "UPI_AUTOPAY", available: false },
                { method_code: "EMANDATE", available: false },
              ],
              emi_options: [],
              renewal_terms: "Month 2+ charges full regular rate.",
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/billing/checkout/start") && init?.method === "POST") {
        return new Response(
          JSON.stringify({ success: true, data: { status: "PENDING_MANDATE", subscription_id: "sub-1" } }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ success: true, data: null }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    container = document.createElement("div");
    document.body.appendChild(container);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    act(() => {
      root = createRoot(container!);
      root.render(
        <QueryClientProvider client={client}>
          <BillingUsagePanel />
        </QueryClientProvider>,
      );
    });

    await act(async () => {
      await vi.waitFor(() =>
        expect(container!.querySelector('[data-testid="plan-card-STARTER_MONTHLY"]')?.getAttribute("data-selected")).toBe("true"),
      );
    });

    const subBtn = container!.querySelector<HTMLButtonElement>('[data-testid="subscribe-plan-STARTER_MONTHLY"]');
    await act(async () => {
      subBtn?.click();
    });

    await act(async () => {
      await vi.waitFor(() =>
        expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/v1/billing/checkout/preview"))).toBe(true),
      );
    });

    // Wait for CheckoutSummaryModal to render transparent 80% + Month 2+ disclosure
    await act(async () => {
      await vi.waitFor(() =>
        expect(document.body.textContent).toContain("From Month 2 onward (full regular price)"),
      );
    });

    const consentCheckbox = document.body.querySelector<HTMLInputElement>('input[type="checkbox"]');
    expect(consentCheckbox).toBeTruthy();
    act(() => {
      consentCheckbox!.click();
    });

    const confirmBtn = Array.from(document.body.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Proceed to Payment Authorization"),
    );
    expect(confirmBtn).toBeTruthy();
    await act(async () => {
      confirmBtn!.click();
    });

    await act(async () => {
      await vi.waitFor(() =>
        expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/v1/billing/checkout/start"))).toBe(true),
      );
    });
    const checkout = fetchMock.mock.calls.find(([url]) => String(url).includes("/api/v1/billing/checkout/start"));
    expect(checkout?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(checkout?.[1]?.body))).toMatchObject({
      plan_code: "STARTER_MONTHLY",
      billing_cycle: "MONTHLY",
      duration_months: 1,
      payment_provider: "stripe",
      renewal_mode: "AUTO_MANDATE",
      mandate_method_type: "CARD",
      mandate_consent_accepted: true,
      success_url: `${window.location.origin}/billing?checkout=success`,
      cancel_url: `${window.location.origin}/billing?checkout=cancel`,
    });
  });
});
