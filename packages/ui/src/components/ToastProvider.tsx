"use client";

import React, { createContext, useCallback, useContext, useState } from "react";

export type ToastTone = "success" | "error" | "info" | "warning";

export interface ToastItem {
  id: string;
  message: string;
  tone: ToastTone;
}

interface ToastContextValue {
  pushToast: (message: string, tone?: ToastTone) => void;
  dismissToast: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue>({
  pushToast: () => undefined,
  dismissToast: () => undefined,
});

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}

export function ToastProvider({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (message: string, tone: ToastTone = "info") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
      setTimeout(() => {
        dismissToast(id);
      }, 4500);
    },
    [dismissToast],
  );

  return (
    <ToastContext.Provider value={{ pushToast, dismissToast }}>
      {children}
      {toasts.length > 0 ? (
        <div
          aria-live="polite"
          data-testid="toast-region"
          className="fixed bottom-4 right-4 z-[60] flex max-w-sm flex-col gap-2"
        >
          {toasts.map((toast) => {
            const toneClass =
              toast.tone === "error"
                ? "border-[#E32200] bg-[#E32200] text-white"
                : toast.tone === "success"
                  ? "border-emerald-700 bg-emerald-700 text-white"
                  : toast.tone === "warning"
                    ? "border-[#FF9408] bg-[#FF9408] text-[#100D08]"
                    : "border-[#100D08]/20 bg-[#100D08] text-white dark:border-white/20 dark:bg-white dark:text-[#100D08]";
            return (
              <div
                key={toast.id}
                role="status"
                className={`flex items-center justify-between gap-3 rounded-[8px] border px-3.5 py-2.5 text-xs font-bold shadow-lg ${toneClass}`}
              >
                <span>{toast.message}</span>
                <button
                  type="button"
                  aria-label="Dismiss notification"
                  onClick={() => dismissToast(toast.id)}
                  className="rounded px-1 opacity-80 hover:opacity-100"
                >
                  ×
                </button>
              </div>
            );
          })}
        </div>
      ) : null}
    </ToastContext.Provider>
  );
}
