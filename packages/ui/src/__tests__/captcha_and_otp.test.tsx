import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Captcha } from "../components/Captcha";
import { OtpInput } from "../components/OtpInput";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let root: Root | null = null;
let container: HTMLDivElement | null = null;

afterEach(() => {
  act(() => root?.unmount());
  root = null;
  container?.remove();
  container = null;
  vi.unstubAllGlobals();
});

function render(el: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  act(() => {
    root = createRoot(container!);
    root.render(el);
  });
  return container;
}

describe("Reusable Captcha component", () => {
  it("renders icon-only Listen and Refresh buttons with accessible labels and sends previous_token on refresh", async () => {
    const fetchBodies: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
        if (init?.body) fetchBodies.push(JSON.parse(String(init.body)));
        const idx = fetchBodies.length + 1;
        return new Response(
          JSON.stringify({
            success: true,
            data: {
              challenge_id: `ch-${idx}`,
              svg: "<svg></svg>",
              prompt: "Enter exact characters",
              token: `opaque-token-${idx}`,
              expires_in_seconds: 300,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }),
    );

    const onValidate = vi.fn();
    const el = render(<Captcha onValidate={onValidate} />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await new Promise((r) => setTimeout(r, 25));
    });
    expect(el.querySelector('[data-testid="captcha-timer"]')).not.toBeNull();

    const audioBtn = el.querySelector<HTMLButtonElement>('[data-testid="captcha-audio-btn"]');
    const refreshBtn = el.querySelector<HTMLButtonElement>('[data-testid="captcha-refresh-btn"]');
    expect(audioBtn?.textContent?.trim()).toBe("");
    expect(refreshBtn?.textContent?.trim()).toBe("");
    expect(audioBtn?.getAttribute("aria-label")).toBe("Listen to audio CAPTCHA");
    expect(refreshBtn?.getAttribute("aria-label")).toBe("Refresh CAPTCHA");

    await act(async () => {
      refreshBtn?.click();
    });
    await act(async () => {
      await vi.waitFor(() => expect(fetchBodies.length).toBeGreaterThanOrEqual(1));
    });
    expect(fetchBodies[0]).toEqual({ previous_token: "opaque-token-1" });
  });
});

describe("Reusable OtpInput component", () => {
  it("supports paste completion, resend cooldown, and accessible digit labels", () => {
    const onChange = vi.fn();
    const onComplete = vi.fn();
    const onResend = vi.fn();
    const el = render(
      <OtpInput
        value=""
        onChange={onChange}
        onComplete={onComplete}
        onResend={onResend}
        channel="email"
        maskedDestination="a***n@socionai.example.com"
        expiresInSeconds={240}
        cooldownSeconds={45}
        remainingAttempts={4}
        testIdPrefix="test-otp"
      />,
    );

    const inputs = el.querySelectorAll<HTMLInputElement>('input[data-testid^="test-otp-digit-"]');
    expect(inputs).toHaveLength(6);
    expect(inputs[0]?.getAttribute("aria-label")).toBe("Digit 1 of 6");
    expect(el.querySelector('[data-testid="test-otp-expiry"]')?.textContent).toBe("4:00");
    expect(el.textContent).toContain("4 attempt(s) left");

    const resendBtn = el.querySelector<HTMLButtonElement>('[data-testid="test-otp-resend"]');
    expect(resendBtn?.disabled).toBe(true);
    expect(resendBtn?.textContent).toContain("Resend in 45s");

    act(() => {
      const pasteEvent = new Event("paste", { bubbles: true, cancelable: true }) as ClipboardEvent;
      Object.defineProperty(pasteEvent, "clipboardData", {
        value: { getData: () => "123456" },
      });
      inputs[0]?.dispatchEvent(pasteEvent);
    });
    expect(onChange).toHaveBeenCalledWith("123456");
    expect(onComplete).toHaveBeenCalledWith("123456");
  });
});
