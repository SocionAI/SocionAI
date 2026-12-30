import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import AcceptableUsePage from "../app/acceptable-use/page";
import CookiePolicyPage from "../app/cookies/page";
import NotFound from "../app/not-found";
import SecurityPage from "../app/security/page";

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
  usePathname: () => "/acceptable-use",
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

describe("Customer Portal static legal & 404 smoke tests", () => {
  it("renders AcceptableUsePage policy sections", () => {
    const host = mount(<AcceptableUsePage />);
    expect(host.textContent).toContain("Acceptable Use");
    expect(host.textContent).toContain("Official APIs Only");
    expect(host.textContent).toContain("Human-in-the-Loop Safeguards");
  });

  it("renders CookiePolicyPage session and preference cookie disclosures", () => {
    const host = mount(<CookiePolicyPage />);
    expect(host.textContent).toContain("Cookie & Session Policy");
    expect(host.textContent).toContain("access_token");
    expect(host.textContent).toContain("refresh_token");
    expect(host.textContent).toContain("socion-ai-theme");
  });

  it("renders SecurityPage architecture overview and trust links", () => {
    const host = mount(<SecurityPage />);
    expect(host.textContent).toContain("Security Architecture Overview");
    expect(host.textContent).toContain("AES-256-GCM Credential Vault");
    expect(host.textContent).toContain("PostgreSQL FORCE ROW LEVEL SECURITY");
    expect(host.querySelector('a[href="/contact"]')).not.toBeNull();
  });

  it("renders NotFound with home and dashboard recovery links", () => {
    const host = mount(<NotFound />);
    expect(host.textContent).toContain("404 — Page Not Found");
    expect(host.querySelector('a[href="/"]')).not.toBeNull();
    expect(host.querySelector('a[href="/dashboard"]')).not.toBeNull();
  });
});
