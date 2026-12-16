"use client";

import { useCallback, useEffect, useState } from "react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

export function usePwaInstall(): {
  canInstall: boolean;
  promptInstall: () => Promise<void>;
} {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onPrompt = (event: Event): void => {
      event.preventDefault();
      setDeferred(event as BeforeInstallPromptEvent);
    };
    const onInstalled = (): void => setDeferred(null);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  const promptInstall = useCallback(async () => {
    if (!deferred) return;
    await deferred.prompt();
    await deferred.userChoice;
    setDeferred(null);
  }, [deferred]);

  return { canInstall: Boolean(deferred), promptInstall };
}

export interface PwaRegistrarProps {
  swPath?: string;
}

/**
 * Registers the static-asset Progressive Web App service worker on supported browsers.
 * Never intercepts or caches authenticated `/api/` routes.
 */
export function PwaRegistrar({ swPath = "/sw.js" }: PwaRegistrarProps): null {
  useEffect(() => {
    if (
      typeof window === "undefined" ||
      !("serviceWorker" in navigator) ||
      navigator.webdriver ||
      window.location.protocol === "file:"
    ) {
      return;
    }
    void navigator.serviceWorker.register(swPath, { scope: "/" }).catch(() => {
      // Service worker registration is progressive; ignore blocked/unsupported contexts.
    });
  }, [swPath]);

  return null;
}
