"use client";

import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plug, Sliders } from "lucide-react";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

interface PluggableServiceDTO {
  id: string;
  service_key: string;
  category: string;
  display_name: string;
  provider_code: string;
  is_enabled: boolean;
  is_default: boolean;
  public_settings: Record<string, unknown>;
}

export function AdminServiceRegistrySection(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const [catFilter, setCatFilter] = useState<string>("all");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const registryQuery = useQuery({
    queryKey: ["admin-service-registry", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<PluggableServiceDTO[]>("/api/v1/platform/services/registry", { accessToken }))
        .data,
  });

  const updateMutation = useMutation({
    mutationFn: async ({
      service_key,
      patch,
    }: {
      service_key: string;
      patch: Partial<Pick<PluggableServiceDTO, "is_enabled" | "is_default">>;
    }) =>
      (
        await apiRequest<PluggableServiceDTO>(
          `/api/v1/platform/services/registry/${encodeURIComponent(service_key)}`,
          {
            method: "PUT",
            accessToken,
            body: patch,
          },
        )
      ).data,
    onSuccess: async (data) => {
      setErrorMsg(null);
      setFeedback(`Updated ${data.display_name} (${data.is_enabled ? "Enabled" : "Disabled"}).`);
      await queryClient.invalidateQueries({ queryKey: ["admin-service-registry"] });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update service.");
    },
  });

  const items = (registryQuery.data || []).filter(
    (s) => catFilter === "all" || s.category === catFilter,
  );

  return (
    <div className="space-y-5" data-testid="admin-service-registry-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Plug className="h-5 w-5 text-teal-700" />
            Pluggable Service Registry (Dynamic Providers)
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Enable, disable, and set default providers across Telephony, AI, Payments, and Messaging with zero code changes.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(["all", "telephony", "ai", "payment", "messaging"] as const).map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCatFilter(cat)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize ${
                catFilter === cat
                  ? "bg-teal-700 text-white"
                  : "border border-slate-200 text-slate-700 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-xs font-semibold text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-xs font-semibold text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {items.map((svc) => (
          <PulseCard key={svc.service_key} title={svc.display_name}>
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] text-slate-500">{svc.service_key}</span>
                <div className="flex items-center gap-1.5">
                  {svc.is_default && <StatusBadge status="DEFAULT" />}
                  <StatusBadge status={svc.is_enabled ? "ENABLED" : "DISABLED"} />
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-2 font-mono text-[11px] text-slate-600 dark:bg-slate-800/70 dark:text-slate-300">
                <Sliders className="inline h-3 w-3 mr-1" />
                {JSON.stringify(svc.public_settings)}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() =>
                    updateMutation.mutate({
                      service_key: svc.service_key,
                      patch: { is_enabled: !svc.is_enabled },
                    })
                  }
                  className={`flex-1 rounded-lg px-3 py-1.5 font-semibold ${
                    svc.is_enabled
                      ? "border border-slate-300 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
                      : "bg-emerald-600 text-white hover:bg-emerald-500"
                  }`}
                >
                  {svc.is_enabled ? "Disable" : "Enable"}
                </button>
                {!svc.is_default && svc.is_enabled && (
                  <button
                    type="button"
                    onClick={() =>
                      updateMutation.mutate({
                        service_key: svc.service_key,
                        patch: { is_default: true },
                      })
                    }
                    className="inline-flex items-center gap-1 rounded-lg bg-teal-700 px-3 py-1.5 font-semibold text-white hover:bg-teal-500"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Set Default
                  </button>
                )}
              </div>
            </div>
          </PulseCard>
        ))}
      </div>
    </div>
  );
}
