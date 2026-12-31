import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import RefundPolicyPage from "../app/refund-policy/page";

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
  usePathname: () => "/refund-policy",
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

describe("Customer Portal /refund-policy page", () => {
  it("aligns with monthly billing, 15-day embedded trial, and qualified refund timelines without annual-refund claims", () => {
    const host = mount(<RefundPolicyPage />);
    const main = host.querySelector("main");
    const text = main?.textContent || "";

    expect(text).not.toContain("annual subscription");
    expect(text).not.toContain("New annual subscriptions");
    expect(text).not.toContain("5–7 business days");

    expect(text).toContain("15-day trial embedded inside Month 1");
    expect(text).toContain("monthly subscription");
    expect(text).toContain("unused partial months are not automatically refundable");
    expect(text).toContain("payment-provider");
    expect(text).toContain("WhatsApp messaging credits");
  });

  it("renders all four accessible billing and policy links with >= 44px touch targets", () => {
    const host = mount(<RefundPolicyPage />);
    const main = host.querySelector("main");
    const expectedPaths = ["/billing", "/pricing", "/terms", "/contact?topic=billing"];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
    }
  });
});
