"use client";

import type { OAuthCallbackRequestDTO } from "@socion/ts-types";

import {
  BrandLogo,
  FormSubmitButton,
  LoadingSpinner,
  ThemeToggle,
  apiRequest,
} from "@socion/ui";
import React, { useEffect, useRef, useState } from "react";
import {
  createOAuthReturnHandler,
  type OAuthReturnOutcome,
} from "@/utils/oauth-return";
import { useCustomerSessionStore } from "@/store/session";

const completeReturn = createOAuthReturnHandler();
const messages: Record<
  OAuthReturnOutcome,
  { title: string; description: string }
> = {
  connected: {
    title: "Account connected",
    description:
      "Your connection is ready. Return to Connections to choose the accounts you want to use.",
  },
  cancelled: {
    title: "Connection cancelled",
    description:
      "You can return to Connections and start a new authorization whenever you are ready.",
  },
  expired: {
    title: "Connection request expired",
    description:
      "For your security, connection requests last only a few minutes. Return to Connections and try again.",
  },
  invalid: {
    title: "Connection could not be verified",
    description:
      "Open Connections in the workspace where you started and begin a new authorization.",
  },
  session: {
    title: "Your workspace session changed",
    description:
      "Sign in to the original account and workspace, then start again from Connections.",
  },
  failed: {
    title: "Connection could not be completed",
    description:
      "Return to Connections and start a new authorization. Contact your administrator if this continues.",
  },
};

export function OAuthReturnPanel(): React.ReactElement {
  const [outcome, setOutcome] = useState<OAuthReturnOutcome | null>(null);
  const operation = useRef<Promise<OAuthReturnOutcome> | null>(null);
  useEffect(() => {
    let active = true;
    if (!operation.current) {
      const callbackUrl = window.location.href;
      operation.current = Promise.resolve()
        .then(() =>
          completeReturn(callbackUrl, {
            storage: window.localStorage,
            restoreSession: async () => {
              await useCustomerSessionStore.getState().hydrateFromStorage();
              const session = useCustomerSessionStore.getState();
              return {
                userId: session.user?.id ?? null,
                activeOrgId: session.activeOrgId,
                organizationIds: session.organizations
                  .filter((org) => org.status === "ACTIVE")
                  .map((org) => org.organization_id),
              };
            },
            finish: async ({
              providerKey,
              organizationId,
              state,
              redirectUri,
              code,
              error,
            }) => {
              await apiRequest(
                `/api/v1/integrations/oauth/callback/${encodeURIComponent(providerKey)}`,
                {
                  method: "POST",
                  organizationId,
                  includeIdempotencyKey: true,
                  referrerPolicy: "no-referrer",
                  body: {
                    state,
                    redirect_uri: redirectUri,
                    ...(error ? { error } : { code }),
                  } satisfies OAuthCallbackRequestDTO,
                },
              );
            },
          }),
        )
        .catch(() => "invalid" as const);
      // Keep the shared operation before clearing credentials from history and referrers.
      window.history.replaceState(null, "", window.location.pathname);
    }
    void operation.current.then((result) => {
      if (active) setOutcome(result);
    });
    return () => {
      active = false;
    };
  }, []);
  const message = outcome
    ? messages[outcome]
    : {
        title: "Finishing your connection",
        description:
          "We are verifying your workspace session and the authorization returned by your provider.",
      };
  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--socion-surface-secondary)] p-6 text-[var(--socion-text-primary)]">
      <div className="w-full max-w-lg space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <a
            href="/"
            aria-label="Workspace home"
            className="inline-flex items-center rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
          >
            <BrandLogo />
          </a>
          <ThemeToggle />
        </header>
        <section
          aria-labelledby="oauth-return-title"
          aria-busy={!outcome}
          className="space-y-4 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface)] p-6"
        >
          <h1 id="oauth-return-title" className="text-2xl font-semibold">
            {message.title}
          </h1>
          <div
            role={outcome && outcome !== "connected" ? "alert" : "status"}
            aria-live="polite"
          >
            {!outcome && (
              <LoadingSpinner
                label="Verifying connection"
                className="motion-reduce:animate-none"
              />
            )}
            <p className="text-base leading-relaxed text-[var(--socion-text-secondary)]">
              {message.description}
            </p>
          </div>
          {outcome && (
            <FormSubmitButton
              type="button"
              label={
                outcome === "connected"
                  ? "Return to workspace"
                  : "Return and try again"
              }
              onClick={() => window.location.assign("/")}
            />
          )}
        </section>
      </div>
    </main>
  );
}
