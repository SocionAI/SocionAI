"use client";

import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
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
  const queryClient = useQueryClient();

  const [appName, setAppName] = useState("");
  const [wfName, setWfName] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const appsQuery = useQuery({
    queryKey: ["cust-eco-apps", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (await apiRequest<DeveloperAppDTO[]>("/api/v1/ecosystem/developer/apps", { accessToken })).data,
  });

  const wfQuery = useQuery({
    queryKey: ["cust-eco-workflows", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (await apiRequest<VisualWorkflowDTO[]>("/api/v1/ecosystem/workflows", { accessToken })).data,
  });

  const searchQuery = useQuery({
    queryKey: ["cust-eco-search", accessToken, searchQ],
    enabled: Boolean(accessToken),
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
        <p className="text-[11px] font-bold uppercase tracking-wider text-[#E32200]">
          Ecosystem, Low-Code & Enterprise Search
        </p>
        <h3 className="text-base font-bold text-[#100D08] dark:text-white">
          Developer Apps, Visual Workflows & Global Search
        </h3>
      </div>

      {notice && (
        <div className="rounded-[6px] border border-[#E32200]/30 bg-[#E32200]/5 px-3 py-2 text-xs font-medium text-[#100D08] dark:text-white">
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
                className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs text-[#100D08] outline-none focus:border-[#E32200] dark:border-white/15 dark:text-white"
              />
              <button
                type="submit"
                disabled={!appName.trim() || createAppMutation.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
              >
                <Code2 className="h-3.5 w-3.5" />
                Create
              </button>
            </form>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(appsQuery.data ?? []).map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{a.name}</p>
                    <p className="truncate text-[11px] text-[#6B6560]">{a.client_id}</p>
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
                className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs text-[#100D08] outline-none focus:border-[#E32200] dark:border-white/15 dark:text-white"
              />
              <button
                type="submit"
                disabled={!wfName.trim() || createWfMutation.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
              >
                <Workflow className="h-3.5 w-3.5" />
                Add
              </button>
            </form>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(wfQuery.data ?? []).map((w) => (
                <div key={w.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{w.name}</p>
                    <p className="text-[11px] text-[#6B6560]">{w.trigger_type}</p>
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
              <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[#6B6560]" />
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search indexed workspace docs..."
                className="w-full rounded-[6px] border border-[#100D08]/15 bg-transparent py-1.5 pl-8 pr-2.5 text-xs text-[#100D08] outline-none focus:border-[#E32200] dark:border-white/15 dark:text-white"
              />
            </div>
            <div className="max-h-44 space-y-1.5 overflow-y-auto">
              {(searchQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-[#6B6560]">No matching indexed documents.</p>
              ) : (
                (searchQuery.data ?? []).map((d) => (
                  <div key={d.id} className="rounded border border-[#100D08]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
                    <p className="truncate font-semibold">{d.title}</p>
                    <p className="truncate text-[11px] text-[#6B6560]">{d.entity_type} · {d.snippet}</p>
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
