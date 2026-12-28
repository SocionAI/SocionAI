import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import DataDeletionPage from "../app/data-deletion/page";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let mockSearchParams = new URLSearchParams();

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
  usePathname: () => "/data-deletion",
  useSearchParams: () => mockSearchParams,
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
  mockSearchParams = new URLSearchParams();
});

describe("Customer Portal /data-deletion page", () => {
  it("renders accurate provider, soft-delete, audit-log, and Meta callback disclosures without code param", () => {
    const host = mount(<DataDeletionPage />);
    const main = host.querySelector("main");
    const text = main?.textContent || "";

    expect(host.querySelector('[data-testid="data-deletion-code-banner"]')).toBeNull();
    expect(host.querySelector('[data-testid="data-deletion-invalid-code"]')).toBeNull();

    expect(text).toContain("Google Search Console");
    expect(text).toContain("TikTok");
    expect(text).toContain("where supported by the provider");
    expect(text).toContain("soft-delete archival");
    expect(text).toContain("30 calendar days");
    expect(text).toContain("append-only security audit logs");
    expect(text).not.toContain("callback records your deletion confirmation code and purges");
  });

  it("displays qualified confirmation banner for a valid-format ?code= reference", () => {
    mockSearchParams = new URLSearchParams("code=del_0123456789abcdef");
    const host = mount(<DataDeletionPage />);

    const banner = host.querySelector('[data-testid="data-deletion-code-banner"]');
    expect(banner).not.toBeNull();
    expect(banner?.textContent).toContain("del_0123456789abcdef");
    expect(banner?.textContent).toContain("does not confirm that all workspace records have been erased");
  });

  it("rejects malformed or hostile ?code= values without echoing raw query input", () => {
    mockSearchParams = new URLSearchParams("code=bad_format");
    const host1 = mount(<DataDeletionPage />);
    expect(host1.querySelector('[data-testid="data-deletion-code-banner"]')).toBeNull();
    expect(host1.querySelector('[data-testid="data-deletion-invalid-code"]')).not.toBeNull();
    expect(host1.textContent).not.toContain("bad_format");

    act(() => {
      root?.unmount();
    });
    mockSearchParams = new URLSearchParams("code=<script>alert(1)</script>");
    const host2 = mount(<DataDeletionPage />);
    expect(host2.querySelector('[data-testid="data-deletion-code-banner"]')).toBeNull();
    expect(host2.querySelector('[data-testid="data-deletion-invalid-code"]')).not.toBeNull();
    expect(host2.textContent).not.toContain("<script>");
  });

  it("renders all four accessible links with >= 44px touch targets", () => {
    const host = mount(<DataDeletionPage />);
    const main = host.querySelector("main");
    const expectedPaths = [
      "/settings/security",
      "/privacy",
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
