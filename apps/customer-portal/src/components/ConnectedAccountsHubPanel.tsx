"use client";

import type {
  Business,
  ConnectionsOverviewDTO,
  OAuthAuthorizeResponse,
} from "@damco/ts-types";
import {
  ApiClientError,
  ConfirmDialog,
  ProviderBrandIcon,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useRef, useState } from "react";
import {
  OAUTH_COMPLETION_KEY,
  discardPendingOAuth,
  readOAuthCompletion,
  rememberPendingOAuth,
} from "@/utils/oauth-return";
import { useCustomerSessionStore } from "@/store/session";

export interface ConnectedAccountsHubPanelProps {
  onOpenProviderWorkspace: (providerKey: string) => void;
}

function closeAuthorizationPopup(popup: Window | null): void {
  try {
    popup?.close();
  } catch {
    // A browser policy may already have detached the reserved window.
  }
}

function reserveAuthorizationPopup(): Window | null {
  let popup: Window | null = null;
  try {
    // Reserve during the click, before network or hashing can expire activation.
    // noopener features return null even on success; sever the blank opener here.
    popup = window.open("about:blank", "_blank");
    if (!popup) return null;
    popup.opener = null;
    const policy = popup.document.createElement("meta");
    policy.name = "referrer";
    policy.content = "no-referrer";
    popup.document.head.appendChild(policy);
    popup.document.title = "Preparing authorization | GBS AI";
    const status = popup.document.createElement("p");
    status.setAttribute("role", "status");
    status.textContent = "Preparing secure authorization for GBS AI…";
    popup.document.body.appendChild(status);
    return popup;
  } catch {
    closeAuthorizationPopup(popup);
    return null;
  }
}

export function ConnectedAccountsHubPanel({
  onOpenProviderWorkspace,
}: ConnectedAccountsHubPanelProps): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();
  const reservedPopups = useRef(new Set<Window>());

  useEffect(() => {
    const popups = reservedPopups.current;
    return () => {
      for (const popup of popups) closeAuthorizationPopup(popup);
      popups.clear();
    };
  }, []);

  useEffect(() => {
    const refreshCompletedConnection = (event?: StorageEvent): void => {
      if (event && event.key !== OAUTH_COMPLETION_KEY) return;
      try {
        const completion = readOAuthCompletion(window.localStorage);
        if (
          completion?.userId !== user?.id ||
          completion?.organizationId !== activeOrgId
        )
          return;
        window.localStorage.removeItem(OAUTH_COMPLETION_KEY);
        void queryClient.invalidateQueries({
          queryKey: ["integrations-overview"],
        });
        void queryClient.invalidateQueries({
          queryKey: ["customer-dashboard-summary"],
        });
      } catch {
        /* Connections remain available if browser notifications are blocked. */
      }
    };
    window.addEventListener("storage", refreshCompletedConnection);
    refreshCompletedConnection();
    return () =>
      window.removeEventListener("storage", refreshCompletedConnection);
  }, [activeOrgId, queryClient, user?.id]);

  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [selectedBusinessId, setSelectedBusinessId] = useState<string>("");
  const [disconnectTarget, setDisconnectTarget] = useState<{
    id: string;
    label: string;
  } | null>(null);
  const [mapDraft, setMapDraft] = useState<{
    connectionId: string;
    accountId: string;
    accountLabel: string;
  } | null>(null);
  const [mapBusinessId, setMapBusinessId] = useState<string>("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);

  const overviewQuery = useQuery({
    queryKey: [
      "integrations-overview",
      activeOrgId,
      selectedBusinessId,
      user?.id,
    ],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = selectedBusinessId ? `?business_id=${selectedBusinessId}` : "";
      return (
        await apiRequest<ConnectionsOverviewDTO>(
          `/api/v1/integrations/overview${qs}`,
          {
            accessToken,
            organizationId: activeOrgId,
          },
        )
      ).data;
    },
  });

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleConnectOAuth = async (
    providerKey: string,
    providerName: string,
  ): Promise<void> => {
    if (!user || !activeOrgId) return;
    setBusyKey(providerKey);
    setFeedback(null);
    setErrorMsg(null);
    const isSandbox = (): boolean =>
      (
        queryClient.getQueryData<ConnectionsOverviewDTO>([
          "integrations-overview",
          activeOrgId,
          selectedBusinessId,
          user.id,
        ]) ?? overviewQuery.data
      )?.sandbox_mode === true;
    const startsInSandbox = isSandbox();
    let popup = startsInSandbox ? null : reserveAuthorizationPopup();
    if (!startsInSandbox && !popup) {
      setErrorMsg("Your browser blocked the authorization window. Allow popups for GBS AI, then select Connect again.");
      setBusyKey(null);
      return;
    }
    if (popup) reservedPopups.current.add(popup);
    const closeReservedPopup = (): void => {
      if (popup) reservedPopups.current.delete(popup);
      closeAuthorizationPopup(popup);
      popup = null;
    };
    let pendingState: string | null = null;
    try {
      const redirectUri =
        typeof window !== "undefined"
          ? `${window.location.origin}/integrations/callback`
          : "http://localhost:3001/integrations/callback";
      const authRes = await apiRequest<OAuthAuthorizeResponse>(
        `/api/v1/integrations/providers/${providerKey}/authorize`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          includeIdempotencyKey: true,
          body: {
            redirect_uri: redirectUri,
            business_id: selectedBusinessId || null,
            display_label: `${providerName} Connection`,
          },
        },
      );

      if (isSandbox()) {
        closeReservedPopup();
        await apiRequest(
          `/api/v1/integrations/oauth/callback/${encodeURIComponent(providerKey)}`,
          {
            method: "POST",
            accessToken,
            organizationId: activeOrgId,
            includeIdempotencyKey: true,
            body: {
              state: authRes.data.state,
              code: `sandbox_code_${providerKey}_${Date.now()}`,
              redirect_uri: redirectUri,
            },
          },
        );
        setFeedback(`Connected ${providerName} via Sandbox OAuth flow.`);
        await queryClient.invalidateQueries({
          queryKey: ["integrations-overview"],
        });
        await queryClient.invalidateQueries({
          queryKey: ["customer-dashboard-summary"],
        });
      } else if (typeof window !== "undefined") {
        if (!popup || popup.closed) {
          closeReservedPopup();
          setErrorMsg("The authorization window was closed. Select Connect to start again.");
          return;
        }
        const authorizationUrl = new URL(authRes.data.authorization_url);
        if (!["https:", "http:"].includes(authorizationUrl.protocol) || authorizationUrl.username || authorizationUrl.password) {
          throw new Error("Invalid authorization destination.");
        }
        pendingState = authRes.data.state;
        await rememberPendingOAuth(authRes.data.state, {
          providerKey,
          organizationId: activeOrgId,
          userId: user.id,
          redirectUri,
          expiresAt: Date.parse(authRes.data.expires_at),
        });
        if (popup.closed) {
          closeReservedPopup();
          await discardPendingOAuth(pendingState);
          setErrorMsg("The authorization window was closed. Select Connect to start again.");
          return;
        }
        const authorizationLink = popup.document.createElement("a");
        authorizationLink.href = authorizationUrl.href;
        authorizationLink.target = "_self";
        authorizationLink.rel = "noreferrer";
        authorizationLink.referrerPolicy = "no-referrer";
        authorizationLink.hidden = true;
        popup.document.body.appendChild(authorizationLink);
        authorizationLink.click();
        reservedPopups.current.delete(popup);
        popup = null;
        setFeedback(`Opened OAuth authorization for ${providerName}.`);
      }
    } catch {
      closeReservedPopup();
      if (pendingState) await discardPendingOAuth(pendingState);
      setErrorMsg("We couldn't start authorization. Select Connect to try again. Contact your administrator if this continues.");
    } finally {
      setBusyKey(null);
    }
  };

  const handleHealthCheck = async (connectionId: string): Promise<void> => {
    if (!user || !activeOrgId) return;
    setBusyKey(connectionId);
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(
        `/api/v1/integrations/connections/${connectionId}/health-check`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          includeIdempotencyKey: true,
        },
      );
      setFeedback("Connection health probe completed.");
      await queryClient.invalidateQueries({
        queryKey: ["integrations-overview"],
      });
    } catch (err) {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Health check failed.",
      );
    } finally {
      setBusyKey(null);
    }
  };

  const handleDisconnect = async (): Promise<void> => {
    if (!user || !activeOrgId || !disconnectTarget) return;
    try {
      await apiRequest(
        `/api/v1/integrations/connections/${disconnectTarget.id}/disconnect`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          includeIdempotencyKey: true,
          body: {
            reason:
              "Disconnected by workspace operator via Connected Accounts Center",
          },
        },
      );
      setFeedback(`Disconnected ${disconnectTarget.label}.`);
      setDisconnectTarget(null);
      await queryClient.invalidateQueries({
        queryKey: ["integrations-overview"],
      });
      await queryClient.invalidateQueries({
        queryKey: ["customer-dashboard-summary"],
      });
    } catch (err) {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Disconnect failed.",
      );
      setDisconnectTarget(null);
    }
  };

  const handleMapAccount = async (
    e: React.FormEvent<HTMLFormElement>,
  ): Promise<void> => {
    e.preventDefault();
    if (!user || !activeOrgId || !mapDraft || !mapBusinessId) return;
    try {
      await apiRequest(
        `/api/v1/integrations/connections/${mapDraft.connectionId}/accounts/${mapDraft.accountId}/map`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          includeIdempotencyKey: true,
          body: { business_id: mapBusinessId },
        },
      );
      setFeedback(`Mapped '${mapDraft.accountLabel}' to selected business.`);
      setMapDraft(null);
      await queryClient.invalidateQueries({
        queryKey: ["integrations-overview"],
      });
    } catch (err) {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Account mapping failed.",
      );
    }
  };

  const overview = overviewQuery.data;
  const categories = overview
    ? ["ALL", ...Array.from(new Set(overview.providers.map((p) => p.category)))]
    : ["ALL"];
  const visibleProviders = overview
    ? overview.providers.filter(
        (p) => categoryFilter === "ALL" || p.category === categoryFilter,
      )
    : [];

  return (
    <div className="space-y-6" data-testid="connected-accounts-hub-panel">
      <PulseCard
        variant="default"
        eyebrow="CENTRALIZED INTEGRATION HUB"
        title="Connected Social Accounts, Advertising & Analytics Channels"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by Business"
              value={selectedBusinessId}
              onChange={(e) => setSelectedBusinessId(e.target.value)}
              className="rounded-[6px] border border-[#100D08]/20 bg-[#FBEEDB] px-3 py-1.5 text-xs font-bold text-[#100D08] dark:border-white/20 dark:bg-[#26201A] dark:text-white"
            >
              <option value="">All Businesses</option>
              {(businessesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by Provider Category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-[6px] border border-[#100D08]/20 bg-[#FBEEDB] px-3 py-1.5 text-xs font-bold text-[#100D08] dark:border-white/20 dark:bg-[#26201A] dark:text-white"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        }
      
        hint={{
          what: "Displays and manages connected social accounts, advertising & analytics channels controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connected social accounts, advertising & analytics channels governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {feedback && (
          <p role="status" className="mb-4 rounded bg-[#E6F4EA] px-3 py-2 text-xs font-bold text-[#137333]">
            {feedback}
          </p>
        )}
        {errorMsg && (
          <p role="alert" className="mb-4 rounded bg-[#E32200] px-3 py-2 text-xs font-bold text-white">
            {errorMsg}
          </p>
        )}

        {overview && (
          <div className="mb-6 grid gap-3 sm:grid-cols-4">
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-3 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-[11px] font-bold uppercase opacity-70">
                Providers Supported
              </p>
              <p className="text-xl font-bold">
                {overview.summary.total_providers}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-3 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-[11px] font-bold uppercase opacity-70">
                Active Connections
              </p>
              <p
                className="text-xl font-bold"
                data-testid="hub-connected-count"
              >
                {overview.summary.connected_accounts_count}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-3 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-[11px] font-bold uppercase opacity-70">
                Expiring (&lt;7d)
              </p>
              <p className="text-xl font-bold">
                {overview.summary.expiring_soon_count}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-3 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-[11px] font-bold uppercase opacity-70">
                Needs Attention
              </p>
              <p className="text-xl font-bold">
                {overview.summary.attention_required_count}
              </p>
            </div>
          </div>
        )}

        {mapDraft && (
          <form
            onSubmit={(e) => void handleMapAccount(e)}
            className="mb-6 flex flex-wrap items-end gap-3 rounded-[8px] border border-[#E32200] bg-[#FBEEDB]/60 p-4 dark:bg-[#1E1813]"
          >
            <div className="flex-1">
              <p className="text-xs font-bold">
                Map Discovered Account &ldquo;{mapDraft.accountLabel}&rdquo; to
                Business
              </p>
              <select
                value={mapBusinessId}
                onChange={(e) => setMapBusinessId(e.target.value)}
                required
                className="mt-2 w-full rounded border border-[#100D08]/20 bg-white px-3 py-1.5 text-xs text-[#100D08] dark:bg-[#100D08] dark:text-white"
              >
                <option value="">Select Business...</option>
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              className="rounded bg-[#E32200] px-3 py-2 text-xs font-bold uppercase text-white"
            >
              Confirm Mapping
            </button>
            <button
              type="button"
              onClick={() => setMapDraft(null)}
              className="rounded border px-3 py-2 text-xs font-bold"
            >
              Cancel
            </button>
          </form>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          {visibleProviders.map((provider) => (
            <div
              key={provider.provider_key}
              data-testid={`hub-provider-${provider.provider_key}`}
              className="rounded-[8px] border border-[#E5DDD5] bg-white p-4 dark:border-[#3A322C] dark:bg-[#100D08]"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex min-w-0 items-start gap-2.5">
                  <ProviderBrandIcon
                    providerKey={provider.provider_key}
                    size="md"
                    className="mt-0.5"
                  />
                  <div className="min-w-0">
                    <h3 className="truncate text-base font-bold">{provider.name}</h3>
                    <p className="text-xs opacity-70">
                      {provider.category} · {provider.api_version} ·{" "}
                      {provider.webhook_mode}
                    </p>
                  </div>
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    data-testid={`hub-connect-${provider.provider_key}`}
                    disabled={busyKey === provider.provider_key}
                    onClick={() =>
                      void handleConnectOAuth(
                        provider.provider_key,
                        provider.name,
                      )
                    }
                    className="rounded bg-[#E32200] px-2.5 py-1 text-[11px] font-bold uppercase text-white hover:bg-[#94122C] disabled:opacity-50"
                  >
                    {busyKey === provider.provider_key
                      ? "Connecting..."
                      : "Connect"}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      onOpenProviderWorkspace(provider.provider_key)
                    }
                    className="rounded bg-[#FBEEDB] px-2.5 py-1 text-[11px] font-bold uppercase text-[#100D08] hover:bg-[#100D08] hover:text-white dark:bg-[#26201A] dark:text-white"
                  >
                    Open Tool
                  </button>
                </div>
              </div>

              <p className="mt-2 text-xs opacity-80">{provider.description}</p>

              <div className="mt-3 flex flex-wrap gap-1 text-[10px] font-bold uppercase">
                {provider.supported_capabilities.slice(0, 4).map((c) => (
                  <span
                    key={c}
                    className="rounded bg-[#E6F4EA] px-1.5 py-0.5 text-[#137333]"
                  >
                    {c.replaceAll("_", " ")}
                  </span>
                ))}
                {provider.unsupported_capabilities.slice(0, 2).map((c) => (
                  <span
                    key={c}
                    className="rounded bg-[#F3EFEA] px-1.5 py-0.5 text-[#756D65]"
                  >
                    No {c.replaceAll("_", " ")}
                  </span>
                ))}
              </div>

              {provider.connections.length === 0 ? (
                <p className="mt-3 text-xs italic opacity-60">
                  Not connected yet.
                </p>
              ) : (
                <div className="mt-3 space-y-2 border-t border-[#E5DDD5] pt-3 dark:border-[#3A322C]">
                  {provider.connections.map((conn) => (
                    <div
                      key={conn.id}
                      className="rounded bg-[#FAF8F5] p-2.5 text-xs dark:bg-[#1E1813]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="font-bold">{conn.display_label}</p>
                          <p className="text-[11px] opacity-70">
                            Sync: {conn.last_sync_success_at || "Pending"}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <StatusBadge status={conn.status} />
                          <button
                            type="button"
                            disabled={busyKey === conn.id}
                            onClick={() => void handleHealthCheck(conn.id)}
                            className="rounded border px-2 py-0.5 text-[10px] font-bold hover:border-[#E32200]"
                          >
                            Health
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setDisconnectTarget({
                                id: conn.id,
                                label: conn.display_label,
                              })
                            }
                            className="rounded border border-[#E32200]/50 px-2 py-0.5 text-[10px] font-bold text-[#E32200]"
                          >
                            Disconnect
                          </button>
                        </div>
                      </div>

                      {conn.external_accounts.length > 0 && (
                        <div className="mt-2 space-y-1">
                          {conn.external_accounts.map((acc) => (
                            <div
                              key={acc.id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E5DDD5] bg-white px-2 py-1 text-[11px] dark:border-[#3A322C] dark:bg-[#100D08]"
                            >
                              <span>
                                <strong>{acc.display_name}</strong> (
                                {acc.account_type})
                                {acc.mappings.length > 0 &&
                                  ` · Mapped: ${acc.mappings.map((m) => m.business_name).join(", ")}`}
                              </span>
                              <button
                                type="button"
                                onClick={() =>
                                  setMapDraft({
                                    connectionId: conn.id,
                                    accountId: acc.id,
                                    accountLabel: acc.display_name,
                                  })
                                }
                                className="font-bold text-[#E32200] hover:underline"
                              >
                                Map Business
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </PulseCard>

      <ConfirmDialog
        open={Boolean(disconnectTarget)}
        title="Disconnect External Integration?"
        description={`Disconnect '${disconnectTarget?.label ?? ""}' and revoke stored credentials? Existing scheduled posts referencing this account will require reconnection.`}
        confirmLabel="Disconnect Account"
        destructive
        onCancel={() => setDisconnectTarget(null)}
        onConfirm={() => void handleDisconnect()}
      />
    </div>
  );
}
