import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ConfirmDialog,
  type ConfirmDialogProps,
} from "../components/ConfirmDialog";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;

describe("ConfirmDialog keyboard and modal ownership", () => {
  let root: Root;
  let container: HTMLDivElement;
  const extras: HTMLElement[] = [];
  const onCancel = vi.fn();
  const onConfirm = vi.fn();

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    onCancel.mockReset();
    onConfirm.mockReset();
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    extras.splice(0).forEach((element) => element.remove());
  });

  function render(overrides: Partial<ConfirmDialogProps> = {}): void {
    act(() =>
      root.render(
        <ConfirmDialog
          open
          title="Confirm change"
          description="Review this change before continuing."
          onConfirm={onConfirm}
          onCancel={onCancel}
          {...overrides}
        />,
      ),
    );
  }

  function button(kind: "cancel" | "confirm"): HTMLButtonElement {
    return container.querySelector<HTMLButtonElement>(
      `[data-testid="confirm-dialog-${kind}"]`,
    )!;
  }

  function press(key: string, shiftKey = false): KeyboardEvent {
    const event = new KeyboardEvent("keydown", {
      key,
      shiftKey,
      bubbles: true,
      cancelable: true,
    });
    act(() => (document.activeElement ?? window).dispatchEvent(event));
    return event;
  }

  function backgroundButton(): HTMLButtonElement {
    const element = document.createElement("button");
    element.textContent = "Background action";
    document.body.appendChild(element);
    extras.push(element);
    return element;
  }

  it("initially focuses the safe cancel action and links its accessible description", () => {
    render({ destructive: true });
    const dialog = container.querySelector('[role="dialog"]')!;
    expect(document.activeElement).toBe(button("cancel"));
    expect(dialog.getAttribute("aria-modal")).toBe("true");
    expect(
      document.getElementById(dialog.getAttribute("aria-labelledby")!)
        ?.textContent,
    ).toBe("Confirm change");
    expect(
      document.getElementById(dialog.getAttribute("aria-describedby")!)
        ?.textContent,
    ).toContain("Review this change");
  });

  it("wraps Tab and Shift+Tab without leaving the dialog", () => {
    render();
    expect(press("Tab").defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(button("confirm"));
    press("Tab");
    expect(document.activeElement).toBe(button("cancel"));
    press("Tab", true);
    expect(document.activeElement).toBe(button("confirm"));
  });

  it("blocks background focus and restores original inert state and trigger focus", () => {
    const trigger = backgroundButton();
    const alreadyInert = backgroundButton();
    alreadyInert.setAttribute("inert", "");
    trigger.focus();
    render();
    expect(trigger.hasAttribute("inert")).toBe(true);
    expect(container.hasAttribute("inert")).toBe(false);
    trigger.focus();
    expect(container.contains(document.activeElement)).toBe(true);
    render({ open: false });
    expect(trigger.hasAttribute("inert")).toBe(false);
    expect(alreadyInert.hasAttribute("inert")).toBe(true);
    expect(document.activeElement).toBe(trigger);
  });

  it("makes newly inserted background controls inert while open", async () => {
    render();
    let added: HTMLButtonElement;
    await act(async () => {
      added = backgroundButton();
    });
    expect(added!.hasAttribute("inert")).toBe(true);
    render({ open: false });
    expect(added!.hasAttribute("inert")).toBe(false);
  });

  it("keeps busy dialogs focused, ignores Escape and uses current cancellation callback", () => {
    render();
    const updatedCancel = vi.fn();
    render({ busy: true, onCancel: updatedCancel });
    expect(button("cancel").disabled).toBe(true);
    expect(button("confirm").disabled).toBe(true);
    const fallback = container.querySelector<HTMLElement>('[tabindex="-1"]')!;
    expect(document.activeElement).toBe(fallback);
    press("Tab");
    press("Escape");
    expect(document.activeElement).toBe(fallback);
    expect(updatedCancel).not.toHaveBeenCalled();
    render({ busy: false, onCancel: updatedCancel });
    press("Tab", true);
    expect(document.activeElement).toBe(button("confirm"));
    press("Escape");
    expect(updatedCancel).toHaveBeenCalledOnce();
    expect(onCancel).not.toHaveBeenCalled();
  });

  it("uses unique IDs and lets only the top dialog handle keys", () => {
    const upperCancel = vi.fn();
    const first = (
      <ConfirmDialog
        open
        title="First"
        description="First description"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );
    act(() =>
      root.render(
        <>
          {first}
          <ConfirmDialog
            open
            title="Second"
            description="Second description"
            onConfirm={onConfirm}
            onCancel={upperCancel}
          />
        </>,
      ),
    );
    const dialogs = Array.from(
      container.querySelectorAll<HTMLElement>('[role="dialog"]'),
    );
    const [firstDialog, secondDialog] = dialogs;
    if (!firstDialog || !secondDialog)
      throw new Error("Expected both confirmation dialogs.");
    const labels = dialogs.map((dialog) =>
      dialog.getAttribute("aria-labelledby"),
    );
    const descriptions = dialogs.map((dialog) =>
      dialog.getAttribute("aria-describedby"),
    );
    expect(new Set([...labels, ...descriptions]).size).toBe(4);
    expect(firstDialog.hasAttribute("inert")).toBe(true);
    expect(secondDialog.contains(document.activeElement)).toBe(true);
    press("Escape");
    expect(upperCancel).toHaveBeenCalledOnce();
    expect(onCancel).not.toHaveBeenCalled();
    act(() => root.render(<>{first}</>));
    expect(firstDialog.hasAttribute("inert")).toBe(false);
    expect(firstDialog.contains(document.activeElement)).toBe(true);
    press("Escape");
    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("returns focus after unmount and retains existing action contracts", () => {
    const trigger = backgroundButton();
    trigger.focus();
    render();
    act(() => button("confirm").click());
    expect(onConfirm).toHaveBeenCalledOnce();
    act(() => root.render(null));
    expect(document.activeElement).toBe(trigger);
    expect(trigger.hasAttribute("inert")).toBe(false);
  });
});
