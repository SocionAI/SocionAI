"use client";

import type {
  AutomationWorkflowDTO,
  Business,
  LinkedInMemberProfile,
  LinkedInOrganization,
  LinkedInStatusSummary,
} from "@socion/ts-types";
import { apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useEffect, useMemo, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationErrorMessage } from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";

interface LinkedInAutopilotPresetModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (workflow: AutomationWorkflowDTO) => void;
}

const WEEKDAYS = [
  { value: 0, label: "Mon" },
  { value: 1, label: "Tue" },
  { value: 2, label: "Wed" },
  { value: 3, label: "Thu" },
  { value: 4, label: "Fri" },
  { value: 5, label: "Sat" },
  { value: 6, label: "Sun" },
];

export function LinkedInAutopilotPresetModal({
  open,
  onClose,
  onCreated,
}: LinkedInAutopilotPresetModalProps): React.ReactElement | null {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();

  const [name, setName] = useState("LinkedIn AI Autopilot");
  const [businessId, setBusinessId] = useState("");
  const [destinationKey, setDestinationKey] = useState("");
  const [cadence, setCadence] = useState<"daily" | "weekly">("daily");
  const [timezone, setTimezone] = useState(
    () => Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
  );
  const [timeOfDay, setTimeOfDay] = useState("09:00");
  const [daysOfWeek, setDaysOfWeek] = useState<number[]>([0, 2, 4]);
  const [industry, setIndustry] = useState("");
  const [audience, setAudience] = useState("");
  const [tone, setTone] = useState("authoritative");
  const [writingStyle, setWritingStyle] = useState("");
  const [imageStyle, setImageStyle] = useState("photorealistic");
  const [requireApproval, setRequireApproval] = useState(true);
  const [activateImmediately, setActivateImmediately] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const statusQuery = useQuery({
    queryKey: ["linkedin-status", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInStatusSummary>(
          "/api/v1/integrations/linkedin/status",
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const orgsQuery = useQuery({
    queryKey: ["linkedin-orgs", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInOrganization[]>(
          "/api/v1/integrations/linkedin/organizations",
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const membersQuery = useQuery({
    queryKey: ["linkedin-members", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInMemberProfile[]>(
          "/api/v1/integrations/linkedin/members",
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const destinations = useMemo(() => {
    const items: Array<{
      key: string;
      refId: string;
      label: string;
      targetType: "ORGANIZATION" | "MEMBER";
    }> = [];
    for (const org of orgsQuery.data ?? []) {
      if (org.can_publish_org_posts) {
        items.push({
          key: `ORGANIZATION:${org.id}`,
          refId: org.id,
          label: `${org.localized_name} (Company Page)`,
          targetType: "ORGANIZATION",
        });
      }
    }
    for (const member of membersQuery.data ?? []) {
      if (member.can_publish_member_posts) {
        items.push({
          key: `MEMBER:${member.id}`,
          refId: member.id,
          label: `${member.full_name} (Member Profile)`,
          targetType: "MEMBER",
        });
      }
    }
    return items;
  }, [orgsQuery.data, membersQuery.data]);

  useEffect(() => {
    const first = businessesQuery.data?.[0];
    if (!businessId && first) {
      setBusinessId(first.id);
    }
  }, [businessId, businessesQuery.data]);

  useEffect(() => {
    const first = destinations[0];
    if (!destinationKey && first) {
      setDestinationKey(first.key);
    }
  }, [destinationKey, destinations]);

  if (!open) return null;

  const toggleDay = (day: number): void => {
    setDaysOfWeek((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day].sort(),
    );
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    const chosenDest = destinations.find((d) => d.key === destinationKey);
    if (!businessId) {
      setErrorMsg("Select a business profile first.");
      return;
    }
    if (!chosenDest) {
      setErrorMsg(
        "Connect a LinkedIn Company Page or Member Profile in Channels before activating.",
      );
      return;
    }
    if (cadence === "weekly" && daysOfWeek.length === 0) {
      setErrorMsg("Select at least one weekday for weekly posting.");
      return;
    }
    const [hourStr, minStr] = timeOfDay.split(":");
    const hour = Math.min(23, Math.max(0, Number(hourStr) || 9));
    const minute = Math.min(59, Math.max(0, Number(minStr) || 0));

    setSubmitting(true);
    try {
      const res = await apiRequest<AutomationWorkflowDTO>(
        "/api/v1/automations/presets/linkedin-autopilot",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          headers: { "Idempotency-Key": crypto.randomUUID() },
          body: {
            business_id: businessId,
            destination_ref_id: chosenDest.refId,
            destination_label: chosenDest.label,
            target_type: chosenDest.targetType,
            name: name.trim() || "LinkedIn AI Autopilot",
            cadence,
            timezone: timezone.trim() || "UTC",
            hour,
            minute,
            days_of_week: cadence === "weekly" ? daysOfWeek : [],
            industry: industry.trim() || null,
            audience: audience.trim() || null,
            tone: tone.trim() || "authoritative",
            writing_style: writingStyle.trim() || null,
            image_style: imageStyle,
            require_approval: requireApproval,
            activate_immediately: activateImmediately,
          },
        },
      );
      onCreated(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(
        automationErrorMessage(
          err,
          "Could not create LinkedIn AI Autopilot workflow.",
        ),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="linkedin-autopilot-modal-title"
      data-testid="linkedin-autopilot-modal"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-[var(--socion-radius-lg)] border border-[var(--socion-border-subtle)] bg-[var(--socion-surface-card)] p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="linkedin-autopilot-modal-title"
              className="text-xl font-semibold text-[var(--socion-text-primary)]"
            >
              LinkedIn AI Autopilot Setup
            </h2>
            <p className={styles.muted}>
              Automatically research trending topics & hooks, write posts in
              your brand voice with OpenAI, generate visuals, and schedule to
              LinkedIn.
            </p>
          </div>
          <button
            type="button"
            className={styles.button}
            onClick={onClose}
            aria-label="Close LinkedIn Autopilot setup"
          >
            Close
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full border border-[var(--socion-border-subtle)] px-2.5 py-1">
            LinkedIn:{" "}
            {statusQuery.data?.connected
              ? `Connected (${destinations.length} destination${destinations.length === 1 ? "" : "s"})`
              : "Not connected"}
          </span>
          <span className="rounded-full border border-[var(--socion-border-subtle)] px-2.5 py-1">
            AI Pipeline: Topic Research → GPT-4o → GPT Image → LinkedIn Schedule
          </span>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Workflow name</span>
              <input
                type="text"
                className={styles.input}
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </label>
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Business profile</span>
              <select
                className={styles.input}
                value={businessId}
                onChange={(e) => setBusinessId(e.target.value)}
                required
              >
                <option value="">Select business...</option>
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="block space-y-1">
            <span className="text-sm font-medium text-[var(--socion-text-primary)]">LinkedIn publishing destination</span>
            <select
              className={styles.input}
              value={destinationKey}
              onChange={(e) => setDestinationKey(e.target.value)}
              data-testid="linkedin-autopilot-destination-select"
              required
            >
              <option value="">Select LinkedIn Page or Profile...</option>
              {destinations.map((d) => (
                <option key={d.key} value={d.key}>
                  {d.label}
                </option>
              ))}
            </select>
          </label>

          <div className="grid gap-4 sm:grid-cols-3">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Schedule cadence</span>
              <select
                className={styles.input}
                value={cadence}
                onChange={(e) =>
                  setCadence(e.target.value as "daily" | "weekly")
                }
                data-testid="linkedin-autopilot-cadence-select"
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            </label>
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Post time</span>
              <input
                type="time"
                className={styles.input}
                value={timeOfDay}
                onChange={(e) => setTimeOfDay(e.target.value)}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Time zone</span>
              <input
                type="text"
                className={styles.input}
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                placeholder="UTC"
              />
            </label>
          </div>

          {cadence === "weekly" && (
            <div className="space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Days of week</span>
              <div className="flex flex-wrap gap-2">
                {WEEKDAYS.map((day) => {
                  const active = daysOfWeek.includes(day.value);
                  return (
                    <button
                      key={day.value}
                      type="button"
                      onClick={() => toggleDay(day.value)}
                      className={active ? styles.primary : styles.button}
                      aria-pressed={active}
                    >
                      {day.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Industry focus (optional)</span>
              <input
                type="text"
                className={styles.input}
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                placeholder="e.g. B2B SaaS, FinTech, Healthcare"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Target audience (optional)</span>
              <input
                type="text"
                className={styles.input}
                value={audience}
                onChange={(e) => setAudience(e.target.value)}
                placeholder="e.g. Founders, Marketing VPs"
              />
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Tone</span>
              <select
                className={styles.input}
                value={tone}
                onChange={(e) => setTone(e.target.value)}
              >
                <option value="authoritative">Authoritative & Insightful</option>
                <option value="conversational">Conversational & Story-led</option>
                <option value="educational">Educational & Tactical</option>
                <option value="executive">Executive Thought Leadership</option>
              </select>
            </label>
            <label className="block space-y-1">
              <span className="text-sm font-medium text-[var(--socion-text-primary)]">Visual image style</span>
              <select
                className={styles.input}
                value={imageStyle}
                onChange={(e) => setImageStyle(e.target.value)}
              >
                <option value="photorealistic">Photorealistic Editorial</option>
                <option value="corporate">Clean Corporate Illustration</option>
                <option value="minimalist">Minimalist Brand Visual</option>
              </select>
            </label>
          </div>

          <label className="block space-y-1">
            <span className="text-sm font-medium text-[var(--socion-text-primary)]">
              Custom voice & prompt instructions (optional)
            </span>
            <textarea
              className={styles.input}
              rows={2}
              value={writingStyle}
              onChange={(e) => setWritingStyle(e.target.value)}
              placeholder="e.g. Start with a bold contrarian hook, use short 1-2 line paragraphs, end with a question."
            />
          </label>

          <div className="flex flex-wrap gap-6 pt-1 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={requireApproval}
                onChange={(e) => setRequireApproval(e.target.checked)}
                data-testid="linkedin-autopilot-approval-checkbox"
              />
              <span>Require human approval before publishing</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={activateImmediately}
                onChange={(e) => setActivateImmediately(e.target.checked)}
              />
              <span>Activate schedule immediately</span>
            </label>
          </div>

          {errorMsg && (
            <p
              role="alert"
              className="rounded-[var(--socion-radius-md)] border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {errorMsg}
            </p>
          )}

          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <button type="button" className={styles.button} onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className={styles.primary}
              disabled={submitting}
              data-testid="linkedin-autopilot-submit-btn"
            >
              {submitting ? "Creating Autopilot..." : "Create LinkedIn Autopilot"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
