"use client";

import React, { useEffect, useRef, useState } from "react";
import { resolveApiBaseUrl } from "../api-client";
import { LoadingSpinner } from "./LoadingStates";
import type { NewsletterPortalScope } from "./NavigationFooter";

interface NewsletterUnsubscribeActionProps {
  portalScope: NewsletterPortalScope;
}

export function NewsletterUnsubscribeAction({
  portalScope,
}: NewsletterUnsubscribeActionProps): React.ReactElement {
  const [token, setToken] = useState("");
  const [status, setStatus] = useState<
    "loading" | "idle" | "busy" | "done" | "error" | "invalid" | "expired"
  >("loading");
  const tokenRead = useRef(false);

  useEffect(() => {
    if (tokenRead.current) return;
    tokenRead.current = true;
    const hash = window.location.hash;
    const rawToken = hash.startsWith("#token=")
      ? hash.slice("#token=".length)
      : "";
    let decodedToken = "";
    try {
      decodedToken = decodeURIComponent(rawToken);
    } catch {
      if (rawToken) window.history.replaceState(null, "", window.location.pathname);
      setStatus("invalid");
      return;
    }
    setToken(decodedToken);
    setStatus(decodedToken.length >= 32 ? "idle" : "invalid");
    if (rawToken)
      window.history.replaceState(null, "", window.location.pathname);
  }, []);

  const unsubscribe = async (): Promise<void> => {
    if (!token || status === "busy") return;
    setStatus("busy");
    try {
      const response = await fetch(
        `${resolveApiBaseUrl()}/api/v1/public/newsletter/unsubscribe`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "omit",
          body: JSON.stringify({ token, portal_scope: portalScope }),
        },
      );
      const payload = (await response.json()) as {
        data?: {
          unsubscribed?: boolean;
          reason?: "unsubscribed" | "expired" | "invalid_or_used" | null;
        };
      };
      if (!response.ok) {
        throw new Error("Unsubscribe failed");
      }
      if (payload.data?.unsubscribed === true) {
        setStatus("done");
        return;
      }
      if (payload.data?.reason === "expired") {
        setStatus("expired");
        return;
      }
      if (payload.data?.reason === "invalid_or_used") {
        setStatus("invalid");
        return;
      }
      throw new Error("Unsubscribe failed");
    } catch {
      setStatus("error");
    }
  };

  if (status === "loading") {
    return <LoadingSpinner size="sm" label="Checking unsubscribe link" />;
  }

  return (
    <div className="max-w-xl rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
      {status === "invalid" ? (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          This unsubscribe link is invalid, incomplete, or has already been used.
        </p>
      ) : status === "expired" ? (
        <p role="alert" className="text-sm text-amber-700 dark:text-amber-300">
          This unsubscribe link has expired. Please use the link from your most recent email or contact support to update your preferences.
        </p>
      ) : status === "done" ? (
        <p role="status" className="text-sm text-[#0F766E] dark:text-[#2DD4BF]">
          You have been unsubscribed.
        </p>
      ) : status === "error" ? (
        <div>
          <p role="alert" className="text-sm text-red-600 dark:text-red-400">
            We could not process the request. Please try again.
          </p>
          <button
            type="button"
            onClick={() => void unsubscribe()}
            className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-md bg-[#0F766E] px-4 py-2 text-xs font-bold text-white"
          >
            Try again
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => void unsubscribe()}
          disabled={status === "busy"}
          aria-busy={status === "busy"}
          className="inline-flex min-h-11 items-center gap-2 rounded-md bg-[#0F766E] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
        >
          {status === "busy" ? (
            <LoadingSpinner size="sm" label="Unsubscribing" />
          ) : (
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              className="h-4 w-4"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M18 6 6 18M6 6l12 12" />
            </svg>
          )}
          {status === "busy" ? "Unsubscribing..." : "Unsubscribe"}
        </button>
      )}
    </div>
  );
}
