import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BrandLogo } from "../components/BrandLogo";
import { ThemeScript } from "../components/ThemeScript";
import { ThemeToggle } from "../components/ThemeToggle";
import {
  THEME_INITIALIZATION_SCRIPT,
  getThemePreference,
  setThemePreference,
} from "../theme";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;

describe("shared theme preference", () => {
  let root: Root | undefined;
  let container: HTMLDivElement;
  let systemDark = false;
  let media: EventTarget;

  beforeEach(() => {
    window.localStorage.clear();
    document.cookie = "socion-ai-theme=; Max-Age=0; Path=/";
    document.documentElement.removeAttribute("data-theme-preference");
    document.documentElement.removeAttribute("data-theme-session-preference");
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.className = "";
    systemDark = false;
    media = new EventTarget();
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({
        get matches() {
          return systemDark;
        },
        addEventListener: media.addEventListener.bind(media),
        removeEventListener: media.removeEventListener.bind(media),
      })),
    );
    container = document.createElement("div");
    document.body.appendChild(container);
  });

  afterEach(() => {
    act(() => root?.unmount());
    root = undefined;
    container.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    document.cookie = "socion-ai-theme=; Max-Age=0; Path=/";
    window.localStorage.clear();
  });

  function mount(
    content = (
      <>
        <ThemeToggle />
        <ThemeToggle />
        <BrandLogo />
      </>
    ),
  ): void {
    act(() => {
      root = createRoot(container);
      root.render(content);
    });
  }

  it("applies a quick switch immediately to every control and logo, and preserves it on remount", async () => {
    mount();
    const buttons = container.querySelectorAll<HTMLButtonElement>(
      '[data-testid="theme-toggle"]',
    );
    await act(async () => buttons[0]?.click());
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("socion-ai-theme-v1")).toBe("dark");
    expect(document.cookie).toContain("socion-ai-theme=dark");
    expect(buttons[1]?.getAttribute("aria-pressed")).toBe("true");
    expect(buttons[1]?.getAttribute("aria-label")).toBe("Switch to Light Mode");
    expect(
      container.querySelector('[data-logo-variant="dark-knockout"] svg'),
    ).not.toBeNull();
    expect(
      container.querySelector('[data-logo-variant="dark-knockout"]')?.textContent,
    ).toContain("SocionAI");
    act(() => root?.unmount());
    mount();
    expect(
      container
        .querySelector<HTMLButtonElement>('[data-testid="theme-toggle"]')
        ?.getAttribute("aria-pressed"),
    ).toBe("true");
  });

  it("follows system changes only while System is selected", async () => {
    mount();
    await act(async () => {
      systemDark = true;
      media.dispatchEvent(new Event("change"));
    });
    expect(document.documentElement.dataset.theme).toBe("dark");
    const button = container.querySelector<HTMLButtonElement>(
      '[data-testid="theme-toggle"]',
    );
    await act(async () => button?.click());
    expect(document.documentElement.dataset.theme).toBe("light");
    await act(async () => media.dispatchEvent(new Event("change")));
    expect(document.documentElement.dataset.theme).toBe("light");
    await act(async () => {
      setThemePreference("system");
    });
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("synchronizes same-host portal preferences when focus returns", async () => {
    mount();
    await act(async () => {
      document.cookie = "socion-ai-theme=dark; Path=/";
      window.dispatchEvent(new Event("focus"));
    });
    expect(
      container
        .querySelector<HTMLButtonElement>('[data-testid="theme-toggle"]')
        ?.getAttribute("aria-pressed"),
    ).toBe("true");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("synchronizes shared cookie changes without relying on a focus event", async () => {
    const cookieStore = new EventTarget();
    const remove = vi.spyOn(cookieStore, "removeEventListener");
    vi.stubGlobal("cookieStore", cookieStore);
    mount();
    await act(async () => {
      document.cookie = "socion-ai-theme=dark; Path=/";
      cookieStore.dispatchEvent(new Event("change"));
    });
    expect(
      container
        .querySelector<HTMLButtonElement>('[data-testid="theme-toggle"]')
        ?.getAttribute("aria-pressed"),
    ).toBe("true");
    expect(document.documentElement.dataset.theme).toBe("dark");
    act(() => root?.unmount());
    root = undefined;
    expect(remove).toHaveBeenCalledWith("change", expect.any(Function));
  });

  it("initializes the document before hydration using the shared preference", () => {
    window.localStorage.setItem("socion-ai-theme-v1", "light");
    document.cookie = "socion-ai-theme=dark; Path=/";
    window.eval(THEME_INITIALIZATION_SCRIPT);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");
    const markup = renderToStaticMarkup(<ThemeScript nonce="test-nonce" />);
    expect(markup).toContain('nonce="test-nonce"');
    expect(markup).toContain("socion-ai-theme-v1");
  });

  it("uses the system preference for invalid storage and tolerates unavailable storage", () => {
    systemDark = true;
    window.localStorage.setItem("socion-ai-theme-v1", "invalid");
    window.eval(THEME_INITIALIZATION_SCRIPT);
    expect(document.documentElement.dataset.theme).toBe("dark");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("Storage unavailable");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("Storage unavailable");
    });
    expect(() => setThemePreference("light")).not.toThrow();
    expect(getThemePreference()).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("ignores an invalid shared cookie and initializes from the saved portal preference", () => {
    document.cookie = "socion-ai-theme=invalid; Path=/";
    window.localStorage.setItem("socion-ai-theme-v1", "dark");
    window.eval(THEME_INITIALIZATION_SCRIPT);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(getThemePreference()).toBe("dark");
  });

  it("keeps the selected theme when stale cookies remain readable but persistence is rejected", async () => {
    document.cookie = "socion-ai-theme=light; Path=/";
    window.localStorage.setItem("socion-ai-theme-v1", "light");
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("Storage unavailable");
    });
    vi.spyOn(document, "cookie", "get").mockReturnValue("socion-ai-theme=light");
    vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
    mount();
    await act(async () =>
      container.querySelector<HTMLButtonElement>("button")?.click(),
    );
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(getThemePreference()).toBe("dark");
    expect(
      Array.from(
        container.querySelectorAll<HTMLButtonElement>('[data-testid="theme-toggle"]'),
        (btn) => btn.getAttribute("aria-pressed"),
      ),
    ).toEqual(["true", "true"]);
    await act(async () => window.dispatchEvent(new Event("focus")));
    expect(document.documentElement.dataset.theme).toBe("dark");
    act(() => root?.unmount());
    mount();
    expect(
      container
        .querySelector<HTMLButtonElement>('[data-testid="theme-toggle"]')
        ?.getAttribute("aria-pressed"),
    ).toBe("true");
  });

  it("renders an icon-only Sun/Moon toggle with accessible label, tooltip, and 44px touch target", async () => {
    mount();
    const button = container.querySelector<HTMLButtonElement>("button");
    expect(button?.textContent?.trim()).toBe("");
    expect(button?.getAttribute("aria-label")).toBe("Switch to Dark Mode");
    expect(button?.getAttribute("title")).toBe("Switch to Dark Mode");
    expect(button?.className).toContain("min-h-11");
    expect(button?.className).toContain("min-w-11");
    await act(async () => button?.click());
    expect(button?.textContent?.trim()).toBe("");
    expect(button?.getAttribute("aria-label")).toBe("Switch to Light Mode");
    expect(button?.getAttribute("title")).toBe("Switch to Light Mode");
  });

  it("preserves the legacy controlled toggle callback", () => {
    const onToggle = vi.fn();
    mount(<ThemeToggle theme="light" onToggle={onToggle} />);
    act(() => container.querySelector<HTMLButtonElement>("button")?.click());
    expect(onToggle).toHaveBeenCalledTimes(1);
    expect(container.querySelector("select")).toBeNull();
  });
});
