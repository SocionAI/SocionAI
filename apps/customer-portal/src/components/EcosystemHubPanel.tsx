"use client";

import { Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Code2, Search, Workflow } from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { EcosystemParitySuite } from "./EcosystemParitySuite";

interface DeveloperAppDTO {
  id: string;
  name: string;
  client_id: string;
  status: string;
}

interface VisualWorkflowDTO {
  id: string;
  name: string;
  trigger_type: string;
  is_active: boolean;
}

interface SearchDocDTO {
  id: string;
  entity_type: string;
  title: string;
  snippet: string;
}

export function EcosystemHubPanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [appName, setAppName] = useState("");
  const [wfName, setWfName] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const appsQuery = useQuery({
    queryKey: ["cust-eco-apps", user?.id],
    enabled: Boolean(user),
    queryFn: async () =>
      (await apiRequest<DeveloperAppDTO[]>("/api/v1/ecosystem/developer/apps", { accessToken })).data,
  });

  const wfQuery = useQuery({
    queryKey: ["cust-eco-workflows", user?.id],
    enabled: Boolean(user),
    queryFn: async () =>
      (await apiRequest<VisualWorkflowDTO[]>("/api/v1/ecosystem/workflows", { accessToken })).data,
  });

  const searchQuery = useQuery({
    queryKey: ["cust-eco-search", user?.id, searchQ],
    enabled: Boolean(user),
    queryFn: async () =>
      (
        await apiRequest<SearchDocDTO[]>(
          `/api/v1/ecosystem/search/documents?q=${encodeURIComponent(searchQ)}`,
          { accessToken },
        )
      ).data,
  });

  const createAppMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<DeveloperAppDTO & { client_secret: string }>("/api/v1/ecosystem/developer/apps", {
          method: "POST",
          accessToken,
          body: { name: appName.trim(), redirect_uris: [] },
        })
      ).data,
    onSuccess: (data) => {
      setAppName("");
      setNotice(`OAuth App created (${data.client_id}). Copy secret now: ${data.client_secret}`);
      void queryClient.invalidateQueries({ queryKey: ["cust-eco-apps"] });
    },
  });

  const createWfMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<VisualWorkflowDTO>("/api/v1/ecosystem/workflows", {
          method: "POST",
          accessToken,
          body: { name: wfName.trim(), trigger_type: "WEBHOOK", nodes_json: [], edges_json: [] },
        })
      ).data,
    onSuccess: () => {
      setWfName("");
      setNotice("Visual workflow created.");
      void queryClient.invalidateQueries({ queryKey: ["cust-eco-workflows"] });
    },
  });

  return (
    <div className="space-y-4 pt-4">
      <div>
        <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
          Ecosystem, Low-Code & Enterprise Search
        </p>
        <h3 className="text-base font-bold text-[var(--brand-ink)] dark:text-white">
          Developer Apps, Visual Workflows & Global Search
        </h3>
      </div>

      {notice && (
        <div className="rounded-[6px] border border-[var(--brand-primary)]/30 bg-[var(--brand-primary)]/5 px-3 py-2 text-xs font-medium text-[var(--brand-ink)] dark:text-white">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <PulseCard title="Developer OAuth Apps" eyebrow="DEVELOPER HUB">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!appName.trim()) return;
                createAppMutation.mutate();
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={appName}
                onChange={(e) => setAppName(e.target.value)}
                placeholder="New OAuth app name..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs text-[var(--brand-ink)] outline-none focus:border-[var(--brand-primary)] dark:border-white/15 dark:text-white"
              />
              <Button
                type="submit"
                disabled={!appName.trim()}
                loading={createAppMutation.isPending}
                loadingLabel="Creating"
                icon={<Code2 />}
                size="sm"
              >
                Create
              </Button>
            </form>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(appsQuery.data ?? []).map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{a.name}</p>
                    <p className="truncate text-[11px] text-[#475569]">{a.client_id}</p>
                  </div>
                  <StatusBadge status={a.status} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>

        <PulseCard title="Visual Workflow Studio" eyebrow="LOW-CODE">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!wfName.trim()) return;
                createWfMutation.mutate();
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={wfName}
                onChange={(e) => setWfName(e.target.value)}
                placeholder="Workflow name..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs text-[var(--brand-ink)] outline-none focus:border-[var(--brand-primary)] dark:border-white/15 dark:text-white"
              />
              <Button
                type="submit"
                disabled={!wfName.trim()}
                loading={createWfMutation.isPending}
                loadingLabel="Adding"
                icon={<Workflow />}
                size="sm"
              >
                Add
              </Button>
            </form>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(wfQuery.data ?? []).map((w) => (
                <div key={w.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{w.name}</p>
                    <p className="text-[11px] text-[#475569]">{w.trigger_type}</p>
                  </div>
                  <StatusBadge status={w.is_active ? "ACTIVE" : "PAUSED"} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>

        <PulseCard title="Enterprise Global Search" eyebrow="SEARCH INDEX">
          <div className="space-y-3">
            <div className="relative flex items-center">
              <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#475569]" />
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search indexed workspace docs..."
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent py-1.5 pl-8 pr-2.5 text-xs text-[var(--brand-ink)] outline-none focus:border-[var(--brand-primary)] dark:border-white/15 dark:text-white"
              />
            </div>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(searchQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-[#475569]">No matching indexed documents.</p>
              ) : (
                (searchQuery.data ?? []).map((d) => (
                  <div key={d.id} className="rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                    <p className="truncate font-semibold">{d.title}</p>
                    <p className="truncate text-[11px] text-[#475569]">{d.entity_type} · {d.snippet}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </PulseCard>
      </div>

      <EcosystemParitySuite />
    </div>
  );
}
