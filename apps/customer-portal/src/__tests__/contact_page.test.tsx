import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import ContactPage from "../app/contact/page";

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
  usePathname: () => "/contact",
  useSearchParams: () => mockSearchParams,
}));

const apiRequestMock = vi.fn();

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => apiRequestMock(...args),
  };
});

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
  apiRequestMock.mockReset();
  mockSearchParams = new URLSearchParams();
});

async function flushPromises(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 20));
  });
}

function setInputValue(el: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, val: string) {
  const proto = Object.getPrototypeOf(el);
  const descriptor = Object.getOwnPropertyDescriptor(proto, "value");
  descriptor?.set?.call(el, val);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

describe("Customer Portal /contact page", () => {
  it("renders customer-only copy, distinct icons, and initializes ?topic= safely", () => {
    mockSearchParams = new URLSearchParams("topic=security");
    const host = mount(<ContactPage />);

    expect(host.textContent).toContain("Customer & Enterprise Support");
    expect(host.textContent).toContain("4 hours for Enterprise plans");
    expect(host.textContent).toContain("Enterprise Sales & Onboarding");
    expect(host.textContent).not.toContain("Customer & Partner Support");
    expect(host.textContent).not.toContain("Partner & Enterprise");

    const select = host.querySelector('select[name="topic"]') as HTMLSelectElement;
    expect(select.value).toBe("security");
  });

  it("falls back safely to support for unknown ?topic= query values", () => {
    mockSearchParams = new URLSearchParams("topic=unknown_value");
    const host = mount(<ContactPage />);

    const select = host.querySelector('select[name="topic"]') as HTMLSelectElement;
    expect(select.value).toBe("support");
  });

  it("validates required fields and submits with includeIdempotencyKey: true, preventing duplicate submits", async () => {
    const host = mount(<ContactPage />);

    const form = host.querySelector("form") as HTMLFormElement;
    await act(async () => {
      form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    expect(host.textContent).toContain("Please enter your name, a valid work email");
    expect(apiRequestMock).not.toHaveBeenCalled();

    const nameInput = host.querySelector('input[name="full_name"]') as HTMLInputElement;
    const emailInput = host.querySelector('input[name="email"]') as HTMLInputElement;
    const select = host.querySelector('select[name="topic"]') as HTMLSelectElement;
    const messageInput = host.querySelector('textarea[name="message"]') as HTMLTextAreaElement;

    act(() => {
      setInputValue(nameInput, "  Alex Rivera  ");
      setInputValue(emailInput, "alex@company.com");
      setInputValue(select, "enterprise");
      setInputValue(messageInput, "Need enterprise onboarding SLA details.");
    });

    let resolvePost!: (val: unknown) => void;
    apiRequestMock.mockReturnValueOnce(
      new Promise((resolve) => {
        resolvePost = resolve;
      }),
    );

    await act(async () => {
      form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });

    const submitBtn = host.querySelector('[data-testid="contact-inquiry-submit"]') as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);
    expect(submitBtn.textContent).toContain("Sending...");

    // Duplicate submit while in flight is ignored
    await act(async () => {
      form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    expect(apiRequestMock).toHaveBeenCalledTimes(1);
    expect(apiRequestMock).toHaveBeenCalledWith("/api/v1/platform/public/contact", {
      method: "POST",
      includeIdempotencyKey: true,
      body: {
        full_name: "Alex Rivera",
        email: "alex@company.com",
        topic: "enterprise",
        message: "Need enterprise onboarding SLA details.",
      },
    });

    resolvePost({
      data: {
        inquiry_id: "INQ-12345",
        status: "RECEIVED",
        message: "Thank you. Our team will respond shortly.",
      },
    });
    await flushPromises();

    const successBanner = host.querySelector('[data-testid="contact-inquiry-success"]');
    expect(successBanner).not.toBeNull();
    expect(successBanner?.textContent).toContain("INQ-12345");

    const resetBtn = Array.from(host.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Send another message"),
    ) as HTMLButtonElement;
    expect(resetBtn).toBeDefined();
    act(() => {
      resetBtn.click();
    });
    expect(host.querySelector("form")).not.toBeNull();
  });

  it("displays fallback error banner when API fails", async () => {
    apiRequestMock.mockRejectedValueOnce(new Error("Server unavailable"));
    const host = mount(<ContactPage />);

    const nameInput = host.querySelector('input[name="full_name"]') as HTMLInputElement;
    const emailInput = host.querySelector('input[name="email"]') as HTMLInputElement;
    const messageInput = host.querySelector('textarea[name="message"]') as HTMLTextAreaElement;
    const form = host.querySelector("form") as HTMLFormElement;

    act(() => {
      setInputValue(nameInput, "Alex Rivera");
      setInputValue(emailInput, "alex@company.com");
      setInputValue(messageInput, "Testing failure recovery path.");
    });

    await act(async () => {
      form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushPromises();

    expect(host.textContent).toContain("Unable to submit your inquiry right now.");
  });
});
