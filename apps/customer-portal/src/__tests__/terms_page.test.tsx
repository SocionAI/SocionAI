import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import TermsOfServicePage from "../app/terms/page";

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
  usePathname: () => "/terms",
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

describe("Customer Portal /terms page", () => {
  it("enforces customer-only scope, excludes Partner/Admin terms, and includes TikTok and commercial disclosures", () => {
    const host = mount(<TermsOfServicePage />);
    const main = host.querySelector("main");
    const text = main?.textContent || "";

    expect(text).toContain("SocionAI Workspace");
    expect(text).toContain("Customer Android and iOS mobile applications");
    expect(text).not.toContain("Partner Portal");
    expect(text).not.toContain("Admin Portal");
    expect(text).not.toContain("Partner & Vendor Obligations");

    expect(text).toContain("TikTok");
    expect(text).toContain("15-day trial embedded inside Month 1");
    expect(text).toContain("7-day read-only grace period");
    expect(text).toContain("hard monthly token caps");
    expect(text).toContain("no automatic AI token overage charges");
  });

  it("includes legal safeguards for content ownership, suspension vs termination, and neutral governing agreements", () => {
    const host = mount(<TermsOfServicePage />);
    const text = host.querySelector("main")?.textContent || "";

    expect(text).toContain("retain ownership");
    expect(text).toContain("limited operational license");
    expect(text).toContain("temporarily suspend");
    expect(text).toContain("Customer Order Form or Enterprise Agreement");
    expect(text).toContain("final legal review");
  });

  it("renders all five accessible policy links with >= 44px touch targets", () => {
    const host = mount(<TermsOfServicePage />);
    const main = host.querySelector("main");
    const expectedPaths = [
      "/refund-policy",
      "/acceptable-use",
      "/privacy",
      "/security",
      "/contact",
    ];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
    }
  });
});
