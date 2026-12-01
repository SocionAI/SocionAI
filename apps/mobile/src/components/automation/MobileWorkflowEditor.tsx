import React, { useEffect, useRef, useState } from "react";
import { Alert, Text, View } from "react-native";
import type {
  ApprovalWorkflowResponseDTO,
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationRunDTO,
  AutomationWorkflowDTO,
  Business,
  PaginatedResponse,
} from "@damco/ts-types";
import {
  apiGet,
  apiPost,
  apiPut,
  paginatedRequest,
} from "../../services/apiClient";
import { useMobileSessionStore } from "../../store/session";
import {
  nativeTokens as tokens,
  useNativeTheme,
} from "../../theme/nativeTheme";
import {
  defaultGraph,
  draftIssues,
  factNames,
  isRecord,
  safeAutomationError,
} from "./automationModel";
import { MobileGraphEditor } from "./MobileGraphEditor";
import {
  NativeButton,
  NativeChoice,
  NativeField,
  NativeMessage,
  NativePager,
} from "./NativeAutomationControls";
import { NativeLiteralEditor } from "./NativeLiteralEditor";

export function MobileWorkflowEditor({
  workflow,
  capabilities,
  onSaved,
  onRun,
  onDirty,
}: {
  workflow: AutomationWorkflowDTO | null;
  capabilities: AutomationCapabilitiesDTO;
  onSaved: (workflow: AutomationWorkflowDTO) => void;
  onRun: (run: AutomationRunDTO) => void;
  onDirty: (dirty: boolean) => void;
}) {
  const { activeOrgId } = useMobileSessionStore();
  const { colors } = useNativeTheme();
  const [name, setName] = useState(workflow?.name ?? "");
  const [description, setDescription] = useState(workflow?.description ?? "");
  const [businessId, setBusinessId] = useState(workflow?.business_id ?? "");
  const [graph, setGraph] = useState<AutomationGraphDTO>(
    () => workflow?.draft_graph ?? defaultGraph(capabilities),
  );
  const [revision, setRevision] = useState(workflow?.revision ?? null);
  const snapshot = JSON.stringify({ name, description, businessId, graph });
  const [savedSnapshot, setSavedSnapshot] = useState(snapshot);
  const dirty = snapshot !== savedSnapshot;
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [issues, setIssues] = useState<string[]>([]);
  const [showFacts, setShowFacts] = useState(false);
  const [facts, setFacts] = useState<unknown>({});
  const [businessSearch, setBusinessSearch] = useState("");
  const [businessPage, setBusinessPage] = useState(1);
  const [businessSize, setBusinessSize] = useState(20);
  const [businesses, setBusinesses] =
    useState<PaginatedResponse<Business> | null>(null);
  const [businessError, setBusinessError] = useState("");
  const [businessLoading, setBusinessLoading] = useState(false);
  const [reloadChoices, setReloadChoices] = useState(0);
  const [approvals, setApprovals] = useState<ApprovalWorkflowResponseDTO[]>([]);
  const editable =
    capabilities.permissions.manage && workflow?.status !== "ARCHIVED";
  useEffect(() => {
    onDirty(dirty);
    return () => onDirty(false);
  }, [dirty, onDirty]);
  useEffect(() => {
    if (!editable || workflow) return;
    const controller = new AbortController();
    setBusinessLoading(true);
    setBusinessError("");
    const timer = setTimeout(() => {
      void paginatedRequest<Business>("/api/v1/businesses", {
        organizationId: activeOrgId,
        signal: controller.signal,
        query: {
          page: businessPage,
          page_size: businessSize,
          search: businessSearch,
        },
      })
        .then((result) => {
          if (!controller.signal.aborted) setBusinesses(result);
        })
        .catch(() => {
          if (!controller.signal.aborted)
            setBusinessError(
              "Business choices could not be loaded. Try again.",
            );
        })
        .finally(() => {
          if (!controller.signal.aborted) setBusinessLoading(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [
    activeOrgId,
    editable,
    workflow,
    businessPage,
    businessSize,
    businessSearch,
    reloadChoices,
  ]);
  const needsApproval = graph.nodes.some((node) => node.type === "APPROVAL");
  useEffect(() => {
    if (!editable || !needsApproval) return;
    const controller = new AbortController();
    void apiGet<ApprovalWorkflowResponseDTO[]>("/api/v1/approvals/workflows", {
      organizationId: activeOrgId,
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) setApprovals(result);
      })
      .catch(() => {
        /* Existing selections and the server-side default remain available. */
      });
    return () => controller.abort();
  }, [activeOrgId, editable, needsApproval]);
  const load = (saved: AutomationWorkflowDTO): void => {
    setName(saved.name);
    setDescription(saved.description ?? "");
    setBusinessId(saved.business_id ?? "");
    setGraph(saved.draft_graph);
    setRevision(saved.revision);
    setSavedSnapshot(
      JSON.stringify({
        name: saved.name,
        description: saved.description ?? "",
        businessId: saved.business_id ?? "",
        graph: saved.draft_graph,
      }),
    );
    setIssues([]);
    onDirty(false);
  };
  const check = (): boolean => {
    const found = draftIssues(name, businessId, graph, capabilities);
    setIssues(found);
    setError("");
    setMessage("");
    return found.length === 0;
  };
  const save = async (): Promise<void> => {
    if (!editable || inFlight.current || !check()) return;
    inFlight.current = true;
    setBusy(true);
    try {
      const body = {
        name: name.trim(),
        description: description.trim(),
        graph,
        ...(workflow
          ? { expected_revision: revision }
          : { business_id: businessId }),
      };
      const result = workflow
        ? await apiPut<AutomationWorkflowDTO>(
            `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}`,
            body,
            { organizationId: activeOrgId },
          )
        : await apiPost<AutomationWorkflowDTO>(
            "/api/v1/automations/workflows",
            body,
            { organizationId: activeOrgId },
          );
      load(result);
      setMessage("Workflow draft saved.");
      onSaved(result);
    } catch (failure) {
      setError(
        safeAutomationError(
          failure,
          "We couldn't save this draft. Your changes are still here; try again.",
        ),
      );
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };
  const validate = async (): Promise<void> => {
    if (!editable || inFlight.current || !check()) return;
    inFlight.current = true;
    setBusy(true);
    try {
      await apiPost("/api/v1/automations/validate", graph, {
        organizationId: activeOrgId,
      });
      setMessage(
        "Workflow validation passed. Save your draft before activation.",
      );
    } catch {
      setError(
        "We couldn't validate this workflow. Review its steps and action data, then try again.",
      );
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };
  const changeLifecycle = (
    action: "activate" | "pause" | "archive" | "duplicate",
  ): void => {
    if (!workflow || !editable || dirty || inFlight.current) return;
    Alert.alert(
      `${action.charAt(0).toUpperCase() + action.slice(1)} workflow?`,
      "This change applies to the saved revision. Existing runs have separate run controls.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Confirm",
          style: action === "archive" ? "destructive" : "default",
          onPress: () => {
            void (async () => {
              if (inFlight.current) return;
              inFlight.current = true;
              setBusy(true);
              setError("");
              try {
                const result = await apiPost<AutomationWorkflowDTO>(
                  `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}/lifecycle`,
                  { action, expected_revision: revision },
                  { organizationId: activeOrgId },
                );
                load(result);
                onSaved(result);
                setMessage("Workflow updated.");
              } catch (failure) {
                setError(
                  safeAutomationError(
                    failure,
                    "We couldn't update this workflow. Refresh its saved version and try again.",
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
  const reload = (): void => {
    if (!workflow || inFlight.current) return;
    const perform = async (): Promise<void> => {
      inFlight.current = true;
      setBusy(true);
      setError("");
      try {
        const saved = await apiGet<AutomationWorkflowDTO>(
          `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}`,
          { organizationId: activeOrgId },
        );
        load(saved);
        onSaved(saved);
        setMessage("Saved workflow reloaded.");
      } catch {
        setError(
          "We couldn't reload this workflow. Your local changes have been kept.",
        );
      } finally {
        inFlight.current = false;
        setBusy(false);
      }
    };
    if (dirty)
      Alert.alert(
        "Discard unsaved changes?",
        "Reloading replaces your local changes with the saved workflow.",
        [
          { text: "Keep editing", style: "cancel" },
          {
            text: "Reload saved draft",
            style: "destructive",
            onPress: () => void perform(),
          },
        ],
      );
    else void perform();
  };
  const startRun = async (): Promise<void> => {
    if (
      !workflow ||
      workflow.status !== "ACTIVE" ||
      dirty ||
      !capabilities.permissions.execute ||
      inFlight.current
    )
      return;
    if (
      !isRecord(facts) ||
      Object.keys(facts).some((field) => !factNames.includes(field))
    ) {
      setError("Use only the supported run facts.");
      return;
    }
    inFlight.current = true;
    setBusy(true);
    setError("");
    try {
      const run = await apiPost<AutomationRunDTO>(
        `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}/runs`,
        { facts },
        { organizationId: activeOrgId },
      );
      setShowFacts(false);
      onRun(run);
    } catch (failure) {
      setError(
        safeAutomationError(
          failure,
          "We couldn't start this workflow. Check its status and facts, then try again.",
        ),
      );
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };
  return (
    <View style={{ gap: tokens.space.lg }}>
      <Text
        accessibilityRole="header"
        style={{
          color: colors.text,
          fontSize: tokens.font.title,
          fontWeight: tokens.weight.strong,
        }}
      >
        {workflow ? workflow.name : "New workflow"}
      </Text>
      {workflow && (
        <NativeMessage
          message={`${workflow.status} · Saved revision ${revision} · Active revision ${workflow.active_revision ?? "not activated"}`}
        />
      )}
      {error && <NativeMessage message={error} error />}
      {message && <NativeMessage message={message} />}
      {issues.map((issue) => (
        <NativeMessage key={issue} message={issue} error />
      ))}
      <NativeField
        label="Workflow name"
        value={name}
        maxLength={160}
        disabled={!editable || busy}
        onChange={setName}
      />
      <NativeField
        label="Description"
        value={description}
        maxLength={1000}
        multiline
        disabled={!editable || busy}
        onChange={setDescription}
      />
      {!workflow && editable ? (
        <>
          <NativeField
            label="Search businesses"
            value={businessSearch}
            onChange={(value) => {
              setBusinessSearch(value);
              setBusinessPage(1);
            }}
          />
          <NativeChoice
            label="Business"
            value={businessId}
            disabled={busy || businessLoading}
            options={[
              ...(businessId &&
              !businesses?.items.some((business) => business.id === businessId)
                ? [{ value: businessId, label: "Selected business" }]
                : []),
              ...(businesses?.items ?? []).map((business) => ({
                value: business.id,
                label: business.name,
              })),
            ]}
            onChange={(id) => {
              setBusinessId(id);
              setGraph((current) => ({
                ...current,
                nodes: current.nodes.map((node) =>
                  node.type === "ACTION" &&
                  [
                    "create_campaign",
                    "generate_copy",
                    "schedule_content",
                  ].includes(String(node.config.action))
                    ? {
                        ...node,
                        config: {
                          ...node.config,
                          payload: {
                            ...(isRecord(node.config.payload)
                              ? node.config.payload
                              : {}),
                            business_id: id,
                          },
                        },
                      }
                    : node,
                ),
              }));
            }}
          />
          {businessLoading && (
            <NativeMessage message="Loading business choices..." />
          )}
          {businessError && (
            <>
              <NativeMessage message={businessError} error />
              <NativeButton
                label="Retry business choices"
                onPress={() => setReloadChoices((value) => value + 1)}
              />
            </>
          )}
          {businesses && (
            <NativePager
              meta={businesses.pagination}
              busy={businessLoading}
              onPage={setBusinessPage}
              onSize={(size) => {
                setBusinessSize(size);
                setBusinessPage(1);
              }}
            />
          )}
        </>
      ) : (
        <NativeMessage message="The saved business scope cannot be changed." />
      )}
      <MobileGraphEditor
        graph={graph}
        onChange={setGraph}
        capabilities={capabilities}
        businessId={businessId}
        disabled={!editable || busy}
        approvals={approvals}
      />
      {editable && (
        <>
          <NativeButton
            label="Save draft"
            onPress={() => void save()}
            busy={busy}
          />
          <NativeButton
            label="Validate workflow"
            onPress={() => void validate()}
            disabled={busy}
          />
          {dirty && <NativeMessage message="Unsaved changes" />}
        </>
      )}
      {workflow && (
        <>
          <NativeButton
            label="Reload saved draft"
            onPress={reload}
            disabled={busy}
          />
          {editable && (
            <>
              <NativeButton
                label={
                  workflow.status === "ACTIVE"
                    ? "Pause workflow"
                    : "Activate workflow"
                }
                disabled={busy || dirty}
                onPress={() =>
                  changeLifecycle(
                    workflow.status === "ACTIVE" ? "pause" : "activate",
                  )
                }
              />
              <NativeButton
                label="Duplicate workflow"
                disabled={busy || dirty}
                onPress={() => changeLifecycle("duplicate")}
              />
              <NativeButton
                label="Archive workflow"
                disabled={busy || dirty}
                onPress={() => changeLifecycle("archive")}
              />
            </>
          )}
          {capabilities.permissions.execute && (
            <NativeButton
              label="Run workflow"
              disabled={busy || dirty || workflow.status !== "ACTIVE"}
              onPress={() => setShowFacts((value) => !value)}
            />
          )}
        </>
      )}
      {showFacts && (
        <>
          <NativeMessage message="Provide values required by this trigger and its conditions. Actions use their saved literal data." />
          <NativeLiteralEditor
            label="Run facts"
            rootObject
            allowedFields={factNames}
            value={facts}
            onChange={setFacts}
            disabled={busy}
          />
          <NativeButton
            label="Start run"
            busy={busy}
            onPress={() => void startRun()}
          />
        </>
      )}
    </View>
  );
}
