import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import PartnerContactPage from "../app/contact/page";
import NotFound from "../app/not-found";
import { PartnerAccessDenied } from "../components/PartnerAccessDenied";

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

describe("Partner Portal Access Denied (PAR-WEB-008), public contact & 404 smoke tests", () => {
  it("renders PartnerAccessDenied alert and triggers sign-in callback", () => {
    const onSignInAsPartner = vi.fn();
    const host = mount(<PartnerAccessDenied onSignInAsPartner={onSignInAsPartner} />);
    expect(host.querySelector('[data-testid="partner-access-denied"]')).not.toBeNull();
    expect(host.textContent).toContain("This workspace is reserved for partners.");
    const btn = host.querySelector<HTMLButtonElement>('[data-testid="partner-access-denied-signin"]');
    expect(btn).not.toBeNull();
    act(() => {
      btn?.click();
    });
    expect(onSignInAsPartner).toHaveBeenCalledTimes(1);
  });

  it("renders PartnerContactPage with partner support email", () => {
    const host = mount(<PartnerContactPage />);
    expect(host.textContent).toContain("Partner Support & Onboarding Contact");
    expect(host.textContent).toContain("partners@socionai.com");
  });

  it("renders Partner NotFound recovery links", () => {
    const host = mount(<NotFound />);
    expect(host.textContent).toContain("404 — Page Not Found");
    expect(host.querySelector('a[href="/"]')).not.toBeNull();
    expect(host.querySelector('a[href="/customers"]')).not.toBeNull();
  });
});
