"use client";

import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import { Activity, Headphones, PhoneCall, Radio } from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function TelephonyOpsPanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const [subTab, setSubTab] = useState<"calls" | "live" | "did">("calls");

  const callsQuery = useQuery({
    queryKey: ["telephony-calls", activeOrgId],
    enabled: Boolean(accessToken && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Array<Record<string, unknown>>>("/api/v1/telephony/calls", { accessToken })).data,
  });

  const liveQuery = useQuery({
    queryKey: ["telephony-live-status", activeOrgId],
    enabled: Boolean(accessToken && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Array<Record<string, unknown>>>("/api/v1/telephony/live-status", { accessToken })).data,
  });

  const didQuery = useQuery({
    queryKey: ["telephony-did-routes", activeOrgId],
    enabled: Boolean(accessToken && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Array<Record<string, unknown>>>("/api/v1/telephony/did-routes", { accessToken })).data,
  });

  return (
    <div className="space-y-5" data-testid="telephony-ops-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Headphones className="h-5 w-5 text-teal-700" />
            Cloud Telephony, Live Supervisor & DID Routing
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Call logs with masked numbers, AI sentiment & transcription, live agent presence, and sticky DID routing.
          </p>
        </div>
        <div className="flex gap-2">
          {(
            [
              ["calls", "Call Logs & AI Sentiment"],
              ["live", "User Live Status"],
              ["did", "DID & Sticky Routing"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setSubTab(id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                subTab === id
                  ? "bg-teal-700 text-white"
                  : "border border-slate-200 text-slate-700 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {subTab === "calls" && (
        <PulseCard title="Call Logs & AI Call Intelligence">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-3">Caller</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Disposition</th>
                  <th className="py-2 pr-3">AI Sentiment</th>
                  <th className="py-2">Duration</th>
                </tr>
              </thead>
              <tbody>
                {(callsQuery.data || []).map((c) => (
                  <tr key={String(c.id)} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-3 font-semibold">{String(c.masked_number || "")}</td>
                    <td className="py-2 pr-3">{String(c.dial_mode || "MANUAL")}</td>
                    <td className="py-2 pr-3"><StatusBadge status={String(c.status || "COMPLETED")} /></td>
                    <td className="py-2 pr-3">{String(c.disposition || "—")}</td>
                    <td className="py-2 pr-3">{String(c.sentiment_label || "NEUTRAL")}</td>
                    <td className="py-2">{String(c.duration_sec || 0)}s</td>
                  </tr>
                ))}
                {(callsQuery.data || []).length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-500">
                      No calls logged yet. Use the bottom-right WebRTC Softphone to place a call.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </PulseCard>
      )}

      {subTab === "live" && (
        <PulseCard title="User Live Status Matrix">
          <div className="grid gap-3 md:grid-cols-3">
            {(liveQuery.data || []).map((row) => (
              <div key={String(row.id)} className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                <div className="flex items-center justify-between">
                  <span className="font-bold flex items-center gap-1.5">
                    <Radio className="h-3.5 w-3.5 text-emerald-500" />
                    Agent {String(row.user_id).slice(0, 8)}
                  </span>
                  <StatusBadge status={String(row.status)} />
                </div>
                <div className="mt-2 text-slate-500">
                  VPN: {row.vpn_active ? "Active" : "Off"} · Auto-Answer: {row.auto_answer ? "On" : "Off"}
                </div>
              </div>
            ))}
            {(liveQuery.data || []).length === 0 && (
              <p className="text-xs text-slate-500">No live presence records yet.</p>
            )}
          </div>
        </PulseCard>
      )}

      {subTab === "did" && (
        <PulseCard title="DID & Sticky Agent Routing">
          <div className="space-y-2 text-xs">
            {(didQuery.data || []).map((d) => (
              <div key={String(d.id)} className="flex items-center justify-between rounded-lg border p-3 dark:border-slate-800">
                <div>
                  <div className="font-bold flex items-center gap-1.5">
                    <PhoneCall className="h-3.5 w-3.5 text-teal-700" />
                    {String(d.country_code)} {String(d.did_number)}
                  </div>
                  <div className="text-slate-500">
                    Route: {String(d.route_type)} · Strategy: {String(d.ring_strategy)} · Sticky: {String(d.sticky_mode)}
                  </div>
                </div>
                <Activity className="h-4 w-4 text-emerald-500" />
              </div>
            ))}
            {(didQuery.data || []).length === 0 && (
              <p className="text-xs text-slate-500">No DID routes configured yet.</p>
            )}
          </div>
        </PulseCard>
      )}
    </div>
  );
}
