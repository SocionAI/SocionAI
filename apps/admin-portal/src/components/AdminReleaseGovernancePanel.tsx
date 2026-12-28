"use client";

import type {
  PlatformBackupRecordDTO,
  PlatformDeploymentDTO,
  PlatformEnvironmentDTO,
  PlatformReleaseDTO,
  ReleasePromotionRequestDTO,
} from "@socion/ts-types";
import { ApiClientError, ConfirmDialog, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminReleaseGovernancePanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [releaseTag, setReleaseTag] = useState(`v1.31.1-rc`);
  const [version, setVersion] = useState("1.31.1");
  const [commitSha, setCommitSha] = useState("local-rc-sha");
  const [title, setTitle] = useState("Incremental Platform Release");
  const [changedFilesText, setChangedFilesText] = useState(
    "apps/backend/app/modules/platform_ops/router.py\napps/web-customer/src/app/page.tsx"
  );
  const [backupLabel, setBackupLabel] = useState("pre-deploy-snapshot");
  const [backupEnv, setBackupEnv] = useState("PROD");
  const [deployReleaseId, setDeployReleaseId] = useState("");
  const [deployEnv, setDeployEnv] = useState("QA");
  const [deployBackupId, setDeployBackupId] = useState("");
  const [rollbackConfirm, setRollbackConfirm] = useState<{
    envKey: string;
    releaseId: string;
    releaseTag: string;
  } | null>(null);
  const [rollbackPhrase, setRollbackPhrase] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const envsQuery = useQuery({
    queryKey: ["admin-envs", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<PlatformEnvironmentDTO[]>("/api/v1/platform/environments", { accessToken }))
        .data,
  });

  const releasesQuery = useQuery({
    queryKey: ["admin-releases", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<PlatformReleaseDTO[]>("/api/v1/platform/releases", { accessToken })).data,
  });

  const promosQuery = useQuery({
    queryKey: ["admin-promotions", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<ReleasePromotionRequestDTO[]>("/api/v1/platform/promotions", {
          accessToken,
        })
      ).data,
  });

  const deploymentsQuery = useQuery({
    queryKey: ["admin-deployments", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformDeploymentDTO[]>("/api/v1/platform/deployments", { accessToken })
      ).data,
  });

  const backupsQuery = useQuery({
    queryKey: ["admin-backups", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformBackupRecordDTO[]>("/api/v1/platform/backups", { accessToken })
      ).data,
  });

  const invalidateAll = async (): Promise<void> => {
    await queryClient.invalidateQueries({ queryKey: ["admin-envs"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-releases"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-promotions"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-deployments"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-backups"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-platform-overview"] });
  };

  const handleCreateRelease = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    try {
      const files = changedFilesText
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await apiRequest<PlatformReleaseDTO>("/api/v1/platform/releases", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          release_tag: releaseTag,
          version,
          commit_sha: commitSha,
          branch_name: "dev",
          source_env: "DEV",
          target_env: "QA",
          title,
          changed_files: files,
        },
      });
      setFeedback(`Registered release ${res.data.release_tag} (${res.data.risk_level} risk).`);
      setDeployReleaseId(res.data.id);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create release.");
    }
  };

  const handleRequestPromotion = async (
    releaseId: string,
    fromEnv: string,
    toEnv: string
  ): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/platform/promotions", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: { release_id: releaseId, from_env: fromEnv, to_env: toEnv },
      });
      setFeedback(`Submitted promotion request ${fromEnv} -> ${toEnv}.`);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Promotion request failed.");
    }
  };

  const handleDecidePromotion = async (
    requestId: string,
    decision: "APPROVED" | "REJECTED"
  ): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/platform/promotions/${requestId}/decision`, {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: { decision, comment: `Decision ${decision} from Control Center` },
      });
      setFeedback(`Promotion ${decision}.`);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Approval action failed.");
    }
  };

  const handleToggleLock = async (env: PlatformEnvironmentDTO): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/platform/environments/${env.env_key}`, {
        method: "PATCH",
        accessToken,
        includeIdempotencyKey: true,
        body: { is_deployment_locked: !env.is_deployment_locked },
      });
      setFeedback(`${env.env_key} lock ${!env.is_deployment_locked ? "enabled" : "released"}.`);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Environment update failed.");
    }
  };

  const handleCreateBackup = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<PlatformBackupRecordDTO>("/api/v1/platform/backups", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          environment_key: backupEnv,
          backup_label: backupLabel,
          backup_type: "PRE_DEPLOY",
          storage_location: `backups/${backupEnv.toLowerCase()}_${Date.now()}.sql`,
          mark_verified: true,
        },
      });
      setFeedback(`Backup snapshot recorded: ${res.data.backup_label}`);
      setDeployBackupId(res.data.id);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Backup failed.");
    }
  };

  const handleTriggerDeploy = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!deployReleaseId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<PlatformDeploymentDTO>("/api/v1/platform/deployments", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          environment_key: deployEnv,
          release_id: deployReleaseId,
          pre_deploy_backup_id: deployBackupId || null,
        },
      });
      setFeedback(`Deployment ${res.data.status} on ${res.data.environment_key}.`);
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Deployment blocked.");
    }
  };

  const handleConfirmRollback = async (): Promise<void> => {
    if (!rollbackConfirm) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/platform/rollbacks", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          environment_key: rollbackConfirm.envKey,
          target_release_id: rollbackConfirm.releaseId,
          reason: `Operator rollback triggered for ${rollbackConfirm.envKey}`,
          confirmation_phrase:
            rollbackConfirm.envKey === "PROD" ? rollbackPhrase : "ROLLBACK-NON-PROD",
        },
      });
      setFeedback(`Rolled back ${rollbackConfirm.envKey} to ${rollbackConfirm.releaseTag}.`);
      setRollbackConfirm(null);
      setRollbackPhrase("");
      await invalidateAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Rollback failed.");
      setRollbackConfirm(null);
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-release-governance-panel">
      {feedback && (
        <p
          data-testid="release-gov-feedback"
          className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]"
        >
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p
          data-testid="release-gov-error"
          className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white"
        >
          {errorMsg}
        </p>
      )}

      <PulseCard
        variant="default"
        eyebrow="THREE-ENVIRONMENT ISOLATION"
        title="DEV, QA & PROD Environments"
      
        hint={{
          what: "Displays and manages dev, qa & prod environments controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes dev, qa & prod environments governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-4 md:grid-cols-3">
          {(envsQuery.data ?? []).map((env) => (
            <div
              key={env.env_key}
              className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-base font-bold">{env.env_key}</h3>
                <StatusBadge status={env.is_deployment_locked ? "PAUSED" : "ACTIVE"} />
              </div>
              <p className="mt-1 text-xs opacity-75">{env.display_name}</p>
              <div className="mt-2 space-y-1 font-mono text-[11px] opacity-80">
                <p>Branch: {env.branch_name}</p>
                <p>DB: {env.db_identifier}</p>
                <p>S3: {env.storage_bucket}</p>
                <p>Manual Approval: {env.requires_manual_approval ? "YES" : "NO"}</p>
              </div>
              <button
                type="button"
                onClick={() => void handleToggleLock(env)}
                className="mt-3 rounded border px-2.5 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)]"
              >
                {env.is_deployment_locked ? "Unlock Deploys" : "Lock Deploys"}
              </button>
            </div>
          ))}
        </div>
      </PulseCard>

      <PulseCard
        variant="cream"
        eyebrow="RELEASE IMPACT & PROMOTION GATE"
        title="Register Release, Inspect Impact & Approve Promotions"
      
        hint={{
          what: "Displays and manages register release, inspect impact & approve promotions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes register release, inspect impact & approve promotions governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleCreateRelease(e)} className="grid gap-3 md:grid-cols-4">
          <input
            type="text"
            value={releaseTag}
            onChange={(e) => setReleaseTag(e.target.value)}
            placeholder="Release tag"
            required
            className="rounded border bg-white px-3 py-1.5 text-xs text-[var(--brand-ink)]"
          />
          <input
            type="text"
            value={version}
            onChange={(e) => setVersion(e.target.value)}
            placeholder="Version"
            required
            className="rounded border bg-white px-3 py-1.5 text-xs text-[var(--brand-ink)]"
          />
          <input
            type="text"
            value={commitSha}
            onChange={(e) => setCommitSha(e.target.value)}
            placeholder="Commit SHA"
            required
            className="rounded border bg-white px-3 py-1.5 text-xs text-[var(--brand-ink)]"
          />
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Title"
            required
            className="rounded border bg-white px-3 py-1.5 text-xs text-[var(--brand-ink)]"
          />
          <textarea
            rows={2}
            value={changedFilesText}
            onChange={(e) => setChangedFilesText(e.target.value)}
            placeholder="Changed file paths (one per line)"
            className="rounded border bg-white px-3 py-1.5 font-mono text-xs text-[var(--brand-ink)] md:col-span-3"
          />
          <button
            type="submit"
            data-testid="create-release-submit"
            className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white"
          >
            Create & Analyze Release
          </button>
        </form>

        <div className="mt-5 space-y-2">
          {(releasesQuery.data ?? []).map((rel) => (
            <div
              key={rel.id}
              data-testid={`release-row-${rel.release_tag}`}
              className="rounded border border-[#CBD5E1] bg-white p-3 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-bold">{rel.release_tag}</span> · {rel.title}{" "}
                  <span className="font-mono opacity-70">({rel.commit_sha})</span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={rel.risk_level} />
                  <StatusBadge status={rel.status} />
                  <button
                    type="button"
                    onClick={() => void handleRequestPromotion(rel.id, "DEV", "QA")}
                    className="rounded bg-[var(--brand-ink)] px-2 py-1 text-[10px] font-bold text-white"
                  >
                    Promote DEV→QA
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleRequestPromotion(rel.id, "QA", "PROD")}
                    className="rounded bg-[var(--brand-primary)] px-2 py-1 text-[10px] font-bold text-white"
                  >
                    Promote QA→PROD
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setRollbackConfirm({
                        envKey: "QA",
                        releaseId: rel.id,
                        releaseTag: rel.release_tag,
                      })
                    }
                    className="rounded border px-2 py-1 text-[10px] font-bold"
                  >
                    Rollback QA to This
                  </button>
                </div>
              </div>
              <p className="mt-1.5 opacity-80">{rel.impact_summary}</p>
              <p className="mt-1 font-mono text-[11px] opacity-70">
                Strategy: {rel.deployment_strategy} · Suites:{" "}
                {rel.required_test_suites_json.join(", ")}
              </p>
            </div>
          ))}
        </div>

        {(promosQuery.data ?? []).length > 0 && (
          <div className="mt-5 space-y-2">
            <h4 className="text-xs font-bold uppercase tracking-wider">Promotion Approval Queue</h4>
            {(promosQuery.data ?? []).map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#CBD5E1] bg-white p-3 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              >
                <div>
                  <span className="font-bold">
                    {p.from_env} → {p.to_env}
                  </span>{" "}
                  · Test Gate: {p.test_gate_passed ? "PASS" : "MISSING"} · Dual Approval:{" "}
                  {p.requires_dual_approval ? "REQUIRED" : "STANDARD"}
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={p.status} />
                  {p.status === "PENDING" && (
                    <>
                      <button
                        type="button"
                        onClick={() => void handleDecidePromotion(p.id, "APPROVED")}
                        className="rounded bg-[#137333] px-2.5 py-1 text-[10px] font-bold text-white"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDecidePromotion(p.id, "REJECTED")}
                        className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[10px] font-bold text-white"
                      >
                        Reject
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      <PulseCard
        variant="default"
        eyebrow="DEPLOYMENTS & BACKUPS"
        title="Approval-Gated Deployment Trigger, Snapshot Backups & Rollback Log"
      
        hint={{
          what: "Displays and manages approval-gated deployment trigger, snapshot backups & rollback log controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes approval-gated deployment trigger, snapshot backups & rollback log governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={(e) => void handleCreateBackup(e)} className="space-y-2 rounded border p-3">
            <h4 className="text-xs font-bold uppercase">1. Record Verified Pre-Deploy Backup</h4>
            <div className="flex flex-wrap gap-2">
              <select
                value={backupEnv}
                onChange={(e) => setBackupEnv(e.target.value)}
                className="rounded border px-2 py-1 text-xs text-[var(--brand-ink)]"
              >
                <option value="DEV">DEV</option>
                <option value="QA">QA</option>
                <option value="PROD">PROD</option>
              </select>
              <input
                type="text"
                value={backupLabel}
                onChange={(e) => setBackupLabel(e.target.value)}
                className="flex-1 rounded border px-2 py-1 text-xs text-[var(--brand-ink)]"
                required
              />
              <button
                type="submit"
                className="rounded bg-[var(--brand-ink)] px-3 py-1 text-xs font-bold text-white"
              >
                Record Backup
              </button>
            </div>
            <div className="max-h-32 space-y-1 overflow-y-auto pt-2 text-[11px]">
              {(backupsQuery.data ?? []).map((b) => (
                <div key={b.id} className="flex justify-between">
                  <span>
                    [{b.environment_key}] {b.backup_label}
                  </span>
                  <StatusBadge status={b.status} />
                </div>
              ))}
            </div>
          </form>

          <form onSubmit={(e) => void handleTriggerDeploy(e)} className="space-y-2 rounded border p-3">
            <h4 className="text-xs font-bold uppercase">2. Execute Approval-Gated Deployment</h4>
            <div className="flex flex-wrap gap-2">
              <select
                value={deployEnv}
                onChange={(e) => setDeployEnv(e.target.value)}
                className="rounded border px-2 py-1 text-xs text-[var(--brand-ink)]"
              >
                <option value="DEV">DEV</option>
                <option value="QA">QA</option>
                <option value="PROD">PROD</option>
              </select>
              <select
                value={deployReleaseId}
                onChange={(e) => setDeployReleaseId(e.target.value)}
                required
                className="flex-1 rounded border px-2 py-1 text-xs text-[var(--brand-ink)]"
              >
                <option value="">Select Release...</option>
                {(releasesQuery.data ?? []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.release_tag} ({r.status})
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="rounded bg-[var(--brand-primary)] px-3 py-1 text-xs font-bold text-white"
              >
                Deploy
              </button>
            </div>
            <div className="max-h-32 space-y-1 overflow-y-auto pt-2 text-[11px]">
              {(deploymentsQuery.data ?? []).map((d) => (
                <div key={d.id} className="flex justify-between">
                  <span>
                    [{d.environment_key}] {d.deployment_type} · {d.commit_sha}
                  </span>
                  <StatusBadge status={d.status} />
                </div>
              ))}
            </div>
          </form>
        </div>
      </PulseCard>

      {rollbackConfirm && rollbackConfirm.envKey === "PROD" && (
        <div className="rounded border border-[var(--brand-primary)] bg-white p-4 text-xs text-[var(--brand-ink)]">
          <p className="font-bold">PROD Rollback requires typing ROLLBACK-PROD:</p>
          <input
            type="text"
            value={rollbackPhrase}
            onChange={(e) => setRollbackPhrase(e.target.value)}
            className="mt-2 rounded border px-2 py-1"
          />
        </div>
      )}

      <ConfirmDialog
        open={Boolean(rollbackConfirm)}
        title={`Rollback ${rollbackConfirm?.envKey ?? ""}?`}
        description={`Pin ${rollbackConfirm?.envKey ?? ""} back to release ${rollbackConfirm?.releaseTag ?? ""}?`}
        confirmLabel="Confirm Rollback"
        destructive
        onCancel={() => setRollbackConfirm(null)}
        onConfirm={() => void handleConfirmRollback()}
      />
    </div>
  );
}
