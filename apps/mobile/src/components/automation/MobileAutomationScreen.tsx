import React, { useEffect, useState } from "react";
import { ActivityIndicator, Alert, FlatList, Text, View } from "react-native";
import { useLocalSearchParams, usePreventRemove, useRouter } from "expo-router";
import type {
  AutomationCapabilitiesDTO,
  AutomationDashboardDTO,
  AutomationRunDTO,
  AutomationWorkflowDTO,
  PaginationMeta,
} from "@damco/ts-types";
import { apiGet, paginatedRequest } from "../../services/apiClient";
import { useMobileSessionStore } from "../../store/session";
import {
  nativeTokens as tokens,
  useNativeTheme,
  useNativeThemeStore,
} from "../../theme/nativeTheme";
import { runStatuses, safeAutomationError } from "./automationModel";
import { MobileRunMonitor } from "./MobileRunMonitor";
import { MobileWorkflowEditor } from "./MobileWorkflowEditor";
import {
  NativeButton,
  NativeChoice,
  NativeField,
  NativeMessage,
  NativePager,
} from "./NativeAutomationControls";

const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
export default function MobileAutomationScreen() {
  const { activeOrgId, user } = useMobileSessionStore();
  return <AutomationContent key={`${activeOrgId}-${user?.id}`} />;
}
function AutomationContent() {
  const router = useRouter();
  const params = useLocalSearchParams<{ workflow?: string; run?: string }>();
  const { activeOrgId, organizations, setActiveOrg } = useMobileSessionStore();
  const { colors, preference } = useNativeTheme();
  const setPreference = useNativeThemeStore((state) => state.setPreference);
  const workflowId =
    typeof params.workflow === "string" &&
    (params.workflow === "new" || uuid.test(params.workflow))
      ? params.workflow
      : null;
  const runId =
    typeof params.run === "string" && uuid.test(params.run) ? params.run : null;
  const [capabilities, setCapabilities] =
    useState<AutomationCapabilitiesDTO | null>(null);
  const [capabilityError, setCapabilityError] = useState("");
  const [reload, setReload] = useState(0);
  const [capabilityReload, setCapabilityReload] = useState(0);
  const [dashboard, setDashboard] = useState<AutomationDashboardDTO | null>(
    null,
  );
  const [dashboardError, setDashboardError] = useState(false);
  const [view, setView] = useState<"workflows" | "runs">(
    runId ? "runs" : "workflows",
  );
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(10);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [items, setItems] = useState<
    Array<AutomationWorkflowDTO | AutomationRunDTO>
  >([]);
  const [meta, setMeta] = useState<PaginationMeta | null>(null);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [workflow, setWorkflow] = useState<AutomationWorkflowDTO | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [dirty, setDirty] = useState(false);
  usePreventRemove(dirty, ({ repeat }) => {
    Alert.alert(
      "Discard unsaved changes?",
      "Your saved draft remains available. Changes since the last save will be discarded.",
      [
        { text: "Keep editing", style: "cancel" },
        {
          text: "Discard changes",
          style: "destructive",
          onPress: () => {
            setDirty(false);
            repeat();
          },
        },
      ],
    );
  });
  useEffect(() => {
    const controller = new AbortController();
    setCapabilityError("");
    setCapabilities(null);
    if (!activeOrgId) {
      setCapabilityError(
        "Choose a workspace from Accounts before using automation.",
      );
      setLoading(false);
      return;
    }
    void apiGet<AutomationCapabilitiesDTO>("/api/v1/automations/capabilities", {
      organizationId: activeOrgId,
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) setCapabilities(data);
      })
      .catch((failure: unknown) => {
        if (!controller.signal.aborted)
          setCapabilityError(
            safeAutomationError(
              failure,
              "We couldn't load automation capabilities. Try again.",
            ),
          );
      });
    return () => controller.abort();
  }, [activeOrgId, capabilityReload]);
  const canView = capabilities?.permissions.view === true;
  useEffect(() => {
    if (!canView) return;
    const controller = new AbortController();
    void apiGet<AutomationDashboardDTO>("/api/v1/automations/dashboard", {
      organizationId: activeOrgId,
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) {
          setDashboard(data);
          setDashboardError(false);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setDashboardError(true);
      });
    return () => controller.abort();
  }, [activeOrgId, canView, reload]);
  useEffect(() => {
    if (!canView) return;
    const controller = new AbortController();
    setLoading(true);
    setListError("");
    setItems([]);
    setMeta(null);
    const timer = setTimeout(() => {
      const query = {
        page,
        page_size: size,
        sort_by: "created_at",
        sort_order: "desc",
        ...(view === "workflows"
          ? { search }
          : {
              status,
              workflow_id:
                workflowId && workflowId !== "new" ? workflowId : undefined,
            }),
      };
      void paginatedRequest<AutomationWorkflowDTO | AutomationRunDTO>(
        `/api/v1/automations/${view}`,
        { organizationId: activeOrgId, signal: controller.signal, query },
      )
        .then((data) => {
          if (!controller.signal.aborted) {
            setItems(data.items);
            setMeta(data.pagination);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted)
            setListError(
              "We couldn't load these records. Refresh to try again.",
            );
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [
    activeOrgId,
    canView,
    view,
    page,
    size,
    search,
    status,
    workflowId,
    reload,
  ]);
  useEffect(() => {
    setWorkflow(null);
    setDetailError("");
    if (!canView || !workflowId || workflowId === "new") return;
    const controller = new AbortController();
    setDetailLoading(true);
    void apiGet<AutomationWorkflowDTO>(
      `/api/v1/automations/workflows/${encodeURIComponent(workflowId)}`,
      { organizationId: activeOrgId, signal: controller.signal },
    )
      .then((data) => {
        if (!controller.signal.aborted) setWorkflow(data);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setDetailError(
            "We couldn't load this workflow in the selected workspace.",
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setDetailLoading(false);
      });
    return () => controller.abort();
  }, [activeOrgId, canView, workflowId]);
  const confirmLeave = (next: () => void): void => {
    if (!dirty) next();
    else
      Alert.alert(
        "Discard unsaved changes?",
        "Your saved draft remains available. Changes since the last save will be discarded.",
        [
          { text: "Keep editing", style: "cancel" },
          {
            text: "Discard changes",
            style: "destructive",
            onPress: () => {
              setDirty(false);
              next();
            },
          },
        ],
      );
  };
  const select = (
    selectedWorkflow: string | null,
    selectedRun: string | null = null,
  ): void =>
    confirmLeave(() => {
      setDirty(false);
      router.setParams({
        workflow: selectedWorkflow ?? undefined,
        run: selectedRun ?? undefined,
      });
      setView(selectedRun ? "runs" : "workflows");
      setPage(1);
    });
  const updated = (): void => setReload((value) => value + 1);
  const header = (
    <View style={{ gap: tokens.space.lg, marginBottom: tokens.space.lg }}>
      <NativeButton label="Back to Accounts" onPress={() => router.back()} />
      <Text
        accessibilityRole="header"
        style={{
          color: colors.text,
          fontSize: tokens.font.title,
          fontWeight: tokens.weight.strong,
        }}
      >
        GBS AI Marketing automation
      </Text>
      <NativeChoice
        label="Theme"
        value={preference}
        options={[
          { value: "system", label: "System" },
          { value: "light", label: "Light" },
          { value: "dark", label: "Dark" },
        ]}
        onChange={(value) =>
          void setPreference(value as "light" | "dark" | "system")
        }
      />
      <NativeChoice
        label="Workspace"
        value={activeOrgId ?? ""}
        options={organizations.map((organization) => ({
          value: organization.id,
          label: organization.name,
        }))}
        onChange={(id) =>
          confirmLeave(() => {
            router.setParams({ workflow: undefined, run: undefined });
            setActiveOrg(id);
          })
        }
      />
      {capabilityError ? (
        <>
          <NativeMessage message={capabilityError} error />
          <NativeButton
            label="Retry automation capabilities"
            onPress={() => setCapabilityReload((value) => value + 1)}
          />
        </>
      ) : !capabilities ? (
        <ActivityIndicator
          color={colors.primary}
          accessibilityLabel="Loading automation capabilities"
        />
      ) : !canView ? (
        <NativeMessage message="You do not have permission to view automation in this workspace." />
      ) : (
        <>
          <NativeMessage message="Build controlled workflows and follow each execution from start to finish." />
          {dashboard && (
            <View style={{ gap: tokens.space.sm }}>
              <NativeMessage
                message={`${dashboard.workflows} workflows · ${dashboard.active_workflows} active`}
              />
              <NativeMessage
                message={`${dashboard.total_runs} runs · ${dashboard.completed_runs} completed · ${dashboard.failed_runs} failed · ${dashboard.pending_approvals} pending approvals`}
              />
            </View>
          )}
          {dashboardError && (
            <NativeMessage
              message="Automation totals could not be loaded. Refresh to try again."
              error
            />
          )}
          {capabilities.actions
            .filter((action) => !action.available)
            .map((action) => (
              <NativeMessage
                key={action.key}
                message={`${action.label}: ${action.reason || "Unavailable in this workspace."}`}
              />
            ))}
          {capabilities.permissions.manage && (
            <NativeButton label="New workflow" onPress={() => select("new")} />
          )}
          {workflowId && (
            <>
              <NativeButton
                label="Back to all workflows"
                onPress={() => select(null)}
              />
              {detailLoading ? (
                <ActivityIndicator
                  color={colors.primary}
                  accessibilityLabel="Loading workflow"
                />
              ) : detailError ? (
                <NativeMessage message={detailError} error />
              ) : workflowId === "new" ? (
                capabilities.permissions.manage && (
                  <MobileWorkflowEditor
                    key="new"
                    workflow={null}
                    capabilities={capabilities}
                    onDirty={setDirty}
                    onSaved={(saved) => {
                      setWorkflow(saved);
                      setDirty(false);
                      router.setParams({ workflow: saved.id, run: undefined });
                      updated();
                    }}
                    onRun={(run) => {
                      setDirty(false);
                      router.setParams({
                        workflow: run.workflow_id,
                        run: run.id,
                      });
                      setView("runs");
                      updated();
                    }}
                  />
                )
              ) : (
                workflow && (
                  <MobileWorkflowEditor
                    key={workflow.id}
                    workflow={workflow}
                    capabilities={capabilities}
                    onDirty={setDirty}
                    onSaved={(saved) => {
                      setWorkflow(saved);
                      setDirty(false);
                      router.setParams({ workflow: saved.id, run: undefined });
                      updated();
                    }}
                    onRun={(run) => {
                      setDirty(false);
                      router.setParams({
                        workflow: run.workflow_id,
                        run: run.id,
                      });
                      setView("runs");
                      updated();
                    }}
                  />
                )
              )}
            </>
          )}
          {runId && (
            <MobileRunMonitor
              key={runId}
              runId={runId}
              capabilities={capabilities}
              onUpdated={updated}
            />
          )}
          <View
            style={{
              flexDirection: "row",
              flexWrap: "wrap",
              gap: tokens.space.sm,
            }}
          >
            <NativeButton
              label="Workflows"
              selected={view === "workflows"}
              onPress={() => {
                setView("workflows");
                setPage(1);
              }}
            />
            <NativeButton
              label="Runs"
              selected={view === "runs"}
              onPress={() => {
                setView("runs");
                setPage(1);
              }}
            />
            <NativeButton
              label="Refresh records"
              onPress={updated}
              disabled={loading}
            />
          </View>
          {view === "workflows" ? (
            <NativeField
              label="Search workflows"
              value={search}
              onChange={(value) => {
                setSearch(value);
                setPage(1);
              }}
            />
          ) : (
            <NativeChoice
              label="Run status"
              value={status}
              options={[
                { value: "", label: "All statuses" },
                ...runStatuses.map((value) => ({
                  value,
                  label: value.replaceAll("_", " "),
                })),
              ]}
              onChange={(value) => {
                setStatus(value);
                setPage(1);
              }}
            />
          )}
        </>
      )}
    </View>
  );
  return (
    <FlatList<AutomationWorkflowDTO | AutomationRunDTO>
      style={{ flex: 1, backgroundColor: colors.background }}
      contentContainerStyle={{
        padding: tokens.space.lg,
        paddingBottom: tokens.space.xxl,
        gap: tokens.space.md,
      }}
      data={canView ? items : []}
      keyExtractor={(item) => item.id}
      ListHeaderComponent={header}
      keyboardShouldPersistTaps="handled"
      ListEmptyComponent={
        canView ? (
          loading ? (
            <ActivityIndicator
              color={colors.primary}
              accessibilityLabel="Loading automation records"
            />
          ) : listError ? (
            <NativeMessage message={listError} error />
          ) : (
            <NativeMessage
              message={
                view === "workflows"
                  ? "No workflows match this search. Create a workflow or clear your search."
                  : "No runs match this filter. Run an active workflow or choose a different status."
              }
            />
          )
        ) : undefined
      }
      ListFooterComponent={
        canView && meta ? (
          <NativePager
            meta={meta}
            busy={loading}
            onPage={setPage}
            onSize={(value) => {
              setSize(value);
              setPage(1);
            }}
          />
        ) : undefined
      }
      renderItem={({ item }) => (
        <View
          style={{
            padding: tokens.space.lg,
            gap: tokens.space.sm,
            borderWidth: tokens.borderWidth,
            borderColor: colors.border,
            borderRadius: tokens.radius.surface,
            backgroundColor: colors.surface,
          }}
        >
          {"draft_graph" in item ? (
            <>
              <Text
                style={{
                  color: colors.text,
                  fontSize: tokens.font.section,
                  fontWeight: tokens.weight.medium,
                }}
              >
                {item.name}
              </Text>
              <NativeMessage
                message={`${item.status} · Revision ${item.revision}`}
              />
              <NativeButton
                label={`Open ${item.name}`}
                onPress={() => select(item.id)}
              />
            </>
          ) : (
            <>
              <NativeMessage
                message={`${item.status.replaceAll("_", " ")} · ${new Date(item.created_at).toLocaleString()} · Retries ${item.retry_count}`}
              />
              <NativeButton
                label="View run"
                onPress={() => select(item.workflow_id, item.id)}
              />
            </>
          )}
        </View>
      )}
    />
  );
}
