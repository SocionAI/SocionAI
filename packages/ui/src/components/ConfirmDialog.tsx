"use client";

import React, { useEffect, useId, useRef } from "react";

const openDialogs: HTMLElement[] = [];
const previousInert = new Map<HTMLElement, string | null>();
let backgroundObserver: MutationObserver | null = null;
let returnFocus: HTMLElement | null = null;
const focusStyles =
  "focus-visible:[outline:var(--socion-focus-width)_solid_var(--socion-focus)] focus-visible:[outline-offset:var(--socion-focus-offset)]";

function updateBackground(): void {
  previousInert.forEach((value, element) => {
    if (value === null) element.removeAttribute("inert");
    else element.setAttribute("inert", value);
  });
  let current: HTMLElement | null = openDialogs.at(-1) ?? null;
  if (!current) {
    previousInert.clear();
    backgroundObserver?.disconnect();
    backgroundObserver = null;
    return;
  }
  while (current !== document.body && current.parentElement) {
    for (const sibling of current.parentElement.children) {
      if (sibling instanceof HTMLElement && sibling !== current) {
        if (!previousInert.has(sibling))
          previousInert.set(sibling, sibling.getAttribute("inert"));
        sibling.setAttribute("inert", "");
      }
    }
    current = current.parentElement;
  }
}

function focusableElements(dialog: HTMLElement): HTMLElement[] {
  return Array.from(
    dialog.querySelectorAll<HTMLElement>(
      "a[href], button, input, select, textarea, [tabindex]",
    ),
  ).filter((element) => {
    const style = window.getComputedStyle(element);
    return (
      element.tabIndex >= 0 &&
      !element.matches(":disabled") &&
      !element.hidden &&
      !element.closest("[inert]") &&
      style.display !== "none" &&
      style.visibility !== "hidden"
    );
  });
}

export interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  destructive = false,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const callbacks = useRef({ busy, onCancel });
  const instanceId = useId();
  const titleId = `socion-confirm-title-${instanceId}`;
  const descriptionId = `socion-confirm-description-${instanceId}`;

  useEffect(() => {
    callbacks.current = { busy, onCancel };
  }, [busy, onCancel]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!open || !dialog) return;
    const previousFocus =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    if (!openDialogs.length) returnFocus = previousFocus;
    openDialogs.push(dialog);
    updateBackground();
    const focusInside = () =>
      (focusableElements(dialog)[0] ?? contentRef.current)?.focus();
    focusInside();
    if (!backgroundObserver && typeof MutationObserver !== "undefined") {
      backgroundObserver = new MutationObserver(updateBackground);
      backgroundObserver.observe(document.body, {
        childList: true,
        subtree: true,
      });
    }
    const handleKey = (ev: KeyboardEvent) => {
      if (openDialogs.at(-1) !== dialog) return;
      if (ev.key === "Escape") {
        ev.preventDefault();
        ev.stopPropagation();
        if (!callbacks.current.busy) callbacks.current.onCancel();
      } else if (ev.key === "Tab") {
        const elements = focusableElements(dialog);
        const index = elements.indexOf(document.activeElement as HTMLElement);
        ev.preventDefault();
        if (!elements.length) contentRef.current?.focus();
        else {
          const next =
            index < 0
              ? ev.shiftKey
                ? elements.length - 1
                : 0
              : (index + (ev.shiftKey ? -1 : 1) + elements.length) %
                elements.length;
          (elements[next] ?? contentRef.current)?.focus();
        }
      }
    };
    const handleFocus = (ev: FocusEvent) => {
      if (
        openDialogs.at(-1) === dialog &&
        ev.target instanceof Node &&
        !dialog.contains(ev.target)
      )
        focusInside();
    };
    window.addEventListener("keydown", handleKey, true);
    document.addEventListener("focusin", handleFocus);
    return () => {
      window.removeEventListener("keydown", handleKey, true);
      document.removeEventListener("focusin", handleFocus);
      const wasTop = openDialogs.at(-1) === dialog;
      const index = openDialogs.indexOf(dialog);
      if (index >= 0) openDialogs.splice(index, 1);
      updateBackground();
      const target = openDialogs.length ? previousFocus : returnFocus;
      if (!openDialogs.length) returnFocus = null;
      if (wasTop && target?.isConnected && !target.closest("[inert]"))
        target.focus();
    };
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (
      open &&
      busy &&
      dialog &&
      openDialogs.at(-1) === dialog &&
      !focusableElements(dialog).length
    )
      contentRef.current?.focus();
  }, [open, busy]);

  if (!open) return null;

  return (
    <div
      ref={dialogRef}
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/70 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      aria-busy={busy}
      data-testid="socion-confirm-dialog"
    >
      <div
        ref={contentRef}
        tabIndex={-1}
        className={`w-full max-w-md rounded-xl border border-[#CBD5E1] bg-white p-6 shadow-2xl dark:border-[#334155] dark:bg-[#111827] ${focusStyles}`}
      >
        <div className="mb-3 flex items-center gap-2">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              destructive ? "bg-[#DC2626]" : "bg-[#F59E0B]"
            }`}
          />
          <h3
            id={titleId}
            className="text-base font-extrabold text-[#0F172A] dark:text-white"
          >
            {title}
          </h3>
        </div>
        <p
          id={descriptionId}
          className="mb-6 text-sm leading-relaxed text-[#475569] dark:text-[#CBD5E1]"
        >
          {description}
        </p>
        <div className="flex justify-end gap-3">
          <button
            type="button"
            disabled={busy}
            data-testid="confirm-dialog-cancel"
            onClick={onCancel}
            className={`rounded-[6px] border border-[#CBD5E1] bg-transparent px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#0F172A] hover:bg-[#F0FDFA] disabled:opacity-50 dark:border-[#334155] dark:text-white dark:hover:bg-[#1E293B] ${focusStyles}`}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="confirm-dialog-confirm"
            onClick={onConfirm}
            className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white disabled:opacity-50 ${focusStyles} ${
              destructive
                ? "bg-[#DC2626] hover:bg-[#B91C1C]"
                : "bg-[#0F172A] hover:bg-[#1E293B] dark:bg-[#0F766E]"
            }`}
          >
            {busy ? "Working..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
