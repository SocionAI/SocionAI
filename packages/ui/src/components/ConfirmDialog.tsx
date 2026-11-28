"use client";

import React, { useEffect } from "react";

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
  useEffect(() => {
    if (!open) return;
    const handleKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape" && !busy) {
        onCancel();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, busy, onCancel]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#100D08]/70 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="damco-confirm-title"
      data-testid="damco-confirm-dialog"
    >
      <div className="w-full max-w-md rounded-xl border border-[#C8BFB0] bg-white p-6 shadow-2xl dark:border-[#3E352B] dark:bg-[#1C1712]">
        <div className="mb-3 flex items-center gap-2">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              destructive ? "bg-[#E32200]" : "bg-[#F59E0B]"
            }`}
          />
          <h3
            id="damco-confirm-title"
            className="text-base font-extrabold text-[#100D08] dark:text-white"
          >
            {title}
          </h3>
        </div>
        <p className="mb-6 text-sm leading-relaxed text-[#4F473E] dark:text-[#C8BFB0]">
          {description}
        </p>
        <div className="flex justify-end gap-3">
          <button
            type="button"
            disabled={busy}
            data-testid="confirm-dialog-cancel"
            onClick={onCancel}
            className="rounded-[6px] border border-[#C8BFB0] bg-transparent px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#100D08] hover:bg-[#FBEEDB] disabled:opacity-50 dark:border-[#3E352B] dark:text-white dark:hover:bg-[#26201A]"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="confirm-dialog-confirm"
            onClick={onConfirm}
            className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white disabled:opacity-50 ${
              destructive
                ? "bg-[#E32200] hover:bg-[#B81C00]"
                : "bg-[#100D08] hover:bg-[#2B241C] dark:bg-[#E32200]"
            }`}
          >
            {busy ? "Working..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
