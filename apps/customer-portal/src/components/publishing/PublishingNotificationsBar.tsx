"use client";

import type { PublishingNotificationsResponseDTO } from "@socion/ts-types";
import { ApiClientError, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  businessId?: string;
}

export function PublishingNotificationsBar({ businessId }: Props) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [expanded, setExpanded] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const notifQuery = useQuery({
    queryKey: ["publishing-notifications", activeOrgId, businessId ?? ""],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
      const res = await apiRequest<PublishingNotificationsResponseDTO>(
        `/api/v1/publishing/notifications${qs}`,
        authOpts
      );
      const raw = res.data;
      if (raw && typeof raw === "object" && !Array.isArray(raw) && Array.isArray(raw.items)) {
        return raw;
      }
      return { unread_count: 0, items: [] };
    },
  });

  const markReadMutation = useMutation({
    mutationFn: async (notificationId: string) => {
      await apiRequest(`/api/v1/publishing/notifications/${notificationId}/read`, {
        ...authOpts,
        method: "POST",
        includeIdempotencyKey: true,
      });
    },
    onSuccess: async () => {
      setActionError(null);
      await queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] });
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update alert.");
    },
  });

  const markAllMutation = useMutation({
    mutationFn: async () => {
      const qs = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
      await apiRequest(`/api/v1/publishing/notifications/read-all${qs}`, {
        ...authOpts,
        method: "POST",
        includeIdempotencyKey: true,
      });
    },
    onSuccess: async () => {
      setActionError(null);
      await queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] });
    },
    onError: (err) => {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to mark all alerts.");
    },
  });

  const payload = notifQuery.data ?? { unread_count: 0, items: [] };
  const unread = payload.unread_count ?? 0;

  return (
    <div
      className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 dark:border-[#334155] dark:bg-[#1E1914]"
      data-testid="publishing-notifications-bar"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex h-5 min-w-[20px] items-center justify-center rounded-full px-1.5 text-[11px] font-extrabold ${
              unread > 0
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#E2E8F0] text-[#475569] dark:bg-[#2F271E] dark:text-[#CBD5E1]"
            }`}
          >
            {unread}
          </span>
          <span className="text-xs font-bold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
            Publishing Alerts & Lifecycle Notices
          </span>
        </div>
        <div className="flex items-center gap-2">
          {unread > 0 && (
            <button
              type="button"
              disabled={markAllMutation.isPending}
              data-testid="publishing-mark-all-read"
              onClick={() => markAllMutation.mutate()}
              className="rounded border border-[#CBD5E1] px-2.5 py-1 text-[11px] font-bold text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:border-[#334155] dark:text-white dark:hover:bg-[#1E293B]"
            >
              Mark All Read
            </button>
          )}
          <button
            type="button"
            data-testid="publishing-toggle-notifications"
            onClick={() => setExpanded((prev) => !prev)}
            className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[#1E293B] dark:bg-[var(--brand-primary)]"
          >
            {expanded ? "Hide Feed" : `View Feed (${payload.items.length})`}
          </button>
        </div>
      </div>

      {actionError && (
        <p className="mt-2 text-xs font-semibold text-[var(--brand-primary)]">{actionError}</p>
      )}

      {expanded && (
        <div className="mt-3 max-h-60 space-y-2 overflow-y-auto border-t border-[#E2E8F0] pt-2 dark:border-[#334155]">
          {payload.items.length === 0 ? (
            <p className="text-xs text-[#6B6257] dark:text-[#A89E90]">
              No publishing alerts recorded yet.
            </p>
          ) : (
            payload.items.map((n) => (
              <div
                key={n.id}
                className={`flex items-start justify-between gap-3 rounded-md border p-2.5 text-xs ${
                  n.is_read
                    ? "border-[#E2E8F0] bg-white/60 opacity-75 dark:border-[#334155] dark:bg-[#16120E]"
                    : "border-[var(--brand-primary)]/40 bg-white dark:border-[var(--brand-primary)]/50 dark:bg-[#1E293B]"
                }`}
              >
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-[var(--brand-ink)] dark:text-white">{n.title}</span>
                    <span className="rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#475569] dark:bg-[#1E293B] dark:text-[#CBD5E1]">
                      {n.notification_type}
                    </span>
                    {n.approval_instance_id && (
                      <span className="rounded bg-[#0F766E] px-1.5 py-0.5 text-[10px] font-bold text-white">
                        Approval Alert
                      </span>
                    )}
                  </div>
                  <p className="text-[#475569] dark:text-[#CBD5E1]">{n.message}</p>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    disabled={markReadMutation.isPending}
                    onClick={() => markReadMutation.mutate(n.id)}
                    className="shrink-0 rounded border border-[#CBD5E1] px-2 py-1 text-[10px] font-bold uppercase text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:border-[#334155] dark:text-white"
                  >
                    Mark Read
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
