import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import CookiePolicyPage from "../app/cookies/page";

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
  usePathname: () => "/cookies",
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

describe("Customer Portal /cookies page", () => {
  it("documents exact authentication cookie names, lifetimes, Secure behavior, and HttpOnly/SameSite distinction", () => {
    const host = mount(<CookiePolicyPage />);
    const text = host.querySelector("main")?.textContent || "";

    expect(text).toContain("access_token");
    expect(text).toContain("60 minutes");
    expect(text).toContain("refresh_token");
    expect(text).toContain("30 days");
    expect(text).toContain("HttpOnly, SameSite=Strict");
    expect(text).toContain("configured maximum lifetime");
    expect(text).toContain("QA, Staging, and Production");
  });

  it("documents theme cookie/localStorage, workspace & OAuth storage, and absence of optional tracking cookies", () => {
    const host = mount(<CookiePolicyPage />);
    const text = host.querySelector("main")?.textContent || "";

    expect(text).toContain("socion-ai-theme");
    expect(text).toContain("client-readable, SameSite=Lax");
    expect(text).toContain("up to 1 year");
    expect(text).toContain("socion-ai-theme-v1");
    expect(text).toContain("socion-ai:oauth-pending:*");
    expect(text).toContain("Active Workspace");
    expect(text).toContain("no optional advertising or third-party tracking cookies");
    expect(text).toContain("does not delete server-side account records or revoke third-party OAuth provider access");
    expect(text).not.toContain("Partner Portal");
    expect(text).not.toContain("Admin Portal");
  });

  it("renders Deep Slate cards, reduced-motion class, semantic headings, and 44px policy links", () => {
    const host = mount(<CookiePolicyPage />);
    const main = host.querySelector("main");
    expect(main?.querySelectorAll("h2").length).toBe(3);
    expect(main?.querySelector(".socion-hero-enter")).not.toBeNull();

    const cards = Array.from(main?.querySelectorAll("section.rounded-xl") || []);
    expect(cards.length).toBe(3);
    for (const card of cards) {
      expect(card.className).toContain("dark:bg-[#111827]");
      expect(card.className).toContain("dark:border-[#334155]");
    }

    const expectedPaths = ["/privacy", "/security", "/data-deletion", "/contact?topic=security"];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
      expect(link?.getAttribute("aria-label")).toBeTruthy();
    }
  });
});
