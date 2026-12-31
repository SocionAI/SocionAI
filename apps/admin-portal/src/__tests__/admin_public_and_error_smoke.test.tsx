import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import AdminContactPage from "../app/contact/page";
import NotFound from "../app/not-found";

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
  usePathname: () => "/contact",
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

describe("Admin Portal public contact & 404 smoke tests", () => {
  it("renders AdminContactPage with ops, security, and privacy escalation emails", () => {
    const host = mount(<AdminContactPage />);
    expect(host.textContent).toContain("Platform Operations & Security Contact");
    expect(host.textContent).toContain("ops@socionai.com");
    expect(host.textContent).toContain("security@socionai.com");
    expect(host.textContent).toContain("privacy@socionai.com");
  });

  it("renders Admin NotFound return link", () => {
    const host = mount(<NotFound />);
    expect(host.textContent).toContain("Admin route not found");
    expect(host.querySelector('a[href="/"]')).not.toBeNull();
  });
});
