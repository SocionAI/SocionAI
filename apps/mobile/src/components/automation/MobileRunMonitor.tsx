import React, { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Alert, AppState, Text, View } from "react-native";
import type {
  AutomationCapabilitiesDTO,
  AutomationRunDetailDTO,
} from "@damco/ts-types";
import { apiGet, apiPost } from "../../services/apiClient";
import { useMobileSessionStore } from "../../store/session";
import {
  nativeTokens as tokens,
  useNativeTheme,
} from "../../theme/nativeTheme";
import { safeAutomationError, terminalStatuses } from "./automationModel";
import { NativeButton, NativeMessage } from "./NativeAutomationControls";

export function MobileRunMonitor({
  runId,
  capabilities,
  onUpdated,
}: {
  runId: string;
  capabilities: AutomationCapabilitiesDTO;
  onUpdated: () => void;
}) {
  const { activeOrgId } = useMobileSessionStore();
  const { colors } = useNativeTheme();
  const [detail, setDetail] = useState<AutomationRunDetailDTO | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const inFlight = useRef(false);
  useEffect(() => {
    if (!capabilities.permissions.view) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let fetching = false;
    let stopped = false;
    const load = async (): Promise<void> => {
      if (
        fetching ||
        controller.signal.aborted ||
        (AppState.currentState && AppState.currentState !== "active")
      )
        return;
      fetching = true;
      try {
        const data = await apiGet<AutomationRunDetailDTO>(
          `/api/v1/automations/runs/${encodeURIComponent(runId)}`,
          { organizationId: activeOrgId, signal: controller.signal },
        );
        if (controller.signal.aborted) return;
        setDetail(data);
        setError("");
        stopped =
          terminalStatuses.has(data.run.status) || data.run.status === "PAUSED";
        if (!stopped) timer = setTimeout(() => void load(), 4000);
      } catch {
        if (!controller.signal.aborted) {
          setError(
            "We couldn't refresh this run. Try again to check its current status.",
          );
          stopped = true;
        }
      } finally {
        fetching = false;
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    void load();
    const subscription = AppState.addEventListener("change", (state) => {
      if (timer) clearTimeout(timer);
      if (state === "active" && !stopped) void load();
    });
    return () => {
      controller.abort();
      if (timer) clearTimeout(timer);
      subscription.remove();
    };
  }, [activeOrgId, runId, capabilities.permissions.view, refresh]);
  const control = (action: "pause" | "resume" | "cancel" | "retry"): void => {
    if (!capabilities.permissions.execute || inFlight.current) return;
    Alert.alert(
      `${action.charAt(0).toUpperCase() + action.slice(1)} this run?`,
      "The server will check this run's current state and your permissions before applying the change.",
      [
        { text: "Keep current state", style: "cancel" },
        {
          text: "Confirm",
          style: action === "cancel" ? "destructive" : "default",
          onPress: () => {
            void (async () => {
              if (inFlight.current) return;
              inFlight.current = true;
              setBusy(true);
              setError("");
              try {
                await apiPost(
                  `/api/v1/automations/runs/${encodeURIComponent(runId)}/control`,
                  { action },
                  { organizationId: activeOrgId },
                );
                setRefresh((value) => value + 1);
                onUpdated();
              } catch (failure) {
                setError(
                  safeAutomationError(
                    failure,
                    "We couldn't update this run. Refresh its status before trying again.",
                  ),
                );
              } finally {
                inFlight.current = false;
                setBusy(false);
              }
            })();
          },
        },
      ],
    );
  };
  if (!capabilities.permissions.view)
    return (
      <NativeMessage message="Run details are unavailable for your role." />
    );
  const run = detail?.run;
  const terminal = run && terminalStatuses.has(run.status);
  const uncertain = detail?.steps.some(
    (step) => step.error_code === "ACTION_OUTCOME_UNCERTAIN",
  );
  return (
    <View
      style={{
        gap: tokens.space.md,
        borderTopWidth: tokens.borderWidth,
        borderTopColor: colors.border,
        paddingTop: tokens.space.lg,
      }}
    >
      <Text
        accessibilityRole="header"
        style={{
          color: colors.text,
          fontSize: tokens.font.section,
          fontWeight: tokens.weight.strong,
        }}
      >
        Run details
      </Text>
      {loading && (
        <ActivityIndicator
          color={colors.primary}
          accessibilityLabel="Loading run details"
        />
      )}
      {error && <NativeMessage message={error} error />}
      <NativeButton
        label="Refresh run"
        disabled={loading || busy}
        onPress={() => {
          setLoading(true);
          setRefresh((value) => value + 1);
        }}
      />
      {run && (
        <>
          <NativeMessage
            message={`${run.status.replaceAll("_", " ")} · Workflow revision ${run.workflow_revision ?? "not supplied"} · Retries ${run.retry_count}`}
          />
          {run.error_code && (
            <NativeMessage
              message={
                run.status === "BLOCKED"
                  ? "This run was blocked. Review its permissions, capabilities and approval requirements."
                  : uncertain
                    ? "A previous action may have completed. Review its result before taking further action; retry is unavailable."
                    : "This run could not finish. Review its step statuses before retrying."
              }
              error
            />
          )}
          {capabilities.permissions.execute && (
            <View style={{ gap: tokens.space.sm }}>
              {!terminal && run.status !== "PAUSED" && (
                <NativeButton
                  label="Pause run"
                  disabled={busy}
                  onPress={() => control("pause")}
                />
              )}
              {run.status === "PAUSED" && (
                <NativeButton
                  label="Resume run"
                  disabled={busy}
                  onPress={() => control("resume")}
                />
              )}
              {!terminal && (
                <NativeButton
                  label="Cancel run"
                  disabled={busy}
                  onPress={() => control("cancel")}
                />
              )}
              {["FAILED", "DEAD_LETTER"].includes(run.status) && (
                <NativeButton
                  label="Retry run"
                  disabled={
                    busy ||
                    uncertain ||
                    run.retry_count >= capabilities.limits.max_attempts
                  }
                  onPress={() => control("retry")}
                />
              )}
            </View>
          )}
          {detail.steps.length === 0 ? (
            <NativeMessage message="No steps have started. Step statuses will appear as this run is processed." />
          ) : (
            detail.steps.map((step, index) => (
              <View
                key={`${step.node_id}-${index}`}
                style={{
                  padding: tokens.space.md,
                  gap: tokens.space.xs,
                  borderWidth: tokens.borderWidth,
                  borderColor: colors.border,
                  borderRadius: tokens.radius.control,
                }}
              >
                <Text
                  style={{
                    color: colors.text,
                    fontWeight: tokens.weight.medium,
                  }}
                >
                  {step.node_label || `Step ${index + 1}`} · {step.node_type}
                </Text>
                <NativeMessage
                  message={`${step.status.replaceAll("_", " ")} · Attempts ${step.attempts}`}
                />
              </View>
            ))
          )}
          <NativeMessage
            message={
              terminal
                ? "This run has reached a final state."
                : run.status === "PAUSED"
                  ? "This run is paused. Resume it to continue."
                  : "Status refreshes while the app is active."
            }
          />
          <NativeMessage message="Step output is kept out of this view to protect customer data." />
        </>
      )}
    </View>
  );
}
