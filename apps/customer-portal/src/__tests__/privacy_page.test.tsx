import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import PrivacyPolicyPage from "../app/privacy/page";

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
    [key: string]: unknown;
  }) => (
    <a href={href} className={className} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/privacy",
}));

let container: HTMLDivElement | null = null;
let root: Root | null = null;

function mount(ui: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => {
    root?.render(ui);
  });
  return container;
}

afterEach(() => {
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
});

describe("Customer Portal /privacy page", () => {
  it("renders accurate payment, Google Search Console, RLS boundary, and data-rights disclosures", () => {
    const host = mount(<PrivacyPolicyPage />);
    const text = host.textContent || "";

    // Accurate payment wording without unverified certification claim
    expect(text).not.toContain("certified payment processors");
    expect(text).toContain("Stripe or Razorpay");

    // Google Search Console included in both disclosures
    const gscMatches = text.match(/Google Search Console/g) ?? [];
    expect(gscMatches.length).toBeGreaterThanOrEqual(2);

    // Accurate RLS non-superuser NOBYPASSRLS boundary
    expect(text).toContain("NOBYPASSRLS");
    expect(text).toContain("database superuser and table-owner administrative roles");

    // Distinct data rights & 30-day processing period with statutory exceptions
    expect(text).toContain("Self-Service OAuth Disconnection");
    expect(text).toContain("Data Export Requests");
    expect(text).toContain("30 calendar days");
    expect(text).toContain("statutory tax and billing compliance");
  });

  it("renders all four accessible privacy and compliance links with >= 44px touch targets", () => {
    const host = mount(<PrivacyPolicyPage />);
    const main = host.querySelector("main");
    expect(main).not.toBeNull();

    const expectedPaths = [
      "/data-deletion",
      "/cookies",
      "/security",
      "/contact?topic=security",
    ];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
    }
  });
});
