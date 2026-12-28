"use client";

import type {
  ApprovalWorkflowResponseDTO,
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationRunDTO,
  AutomationWorkflowDTO,
  Business,
} from "@socion/ts-types";
import {
  Button,
  ConfirmDialog,
  FormErrorBanner,
  FormField,
  FormSubmitButton,
  Pagination,
  SearchInput,
  StatusBadge,
  apiRequest,
  useUnsavedChangesWarning,
  usePaginatedQuery,
} from "@socion/ui";
import { CheckCircle2, Play, RefreshCw } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { AutomationGraphEditor } from "./AutomationGraphEditor";
import { AutomationLiteralEditor } from "./AutomationLiteralEditor";
import {
  automationErrorMessage,
  automationFactNames,
  automationGraphIssues,
  initialAutomationGraph,
  isRecord,
} from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";
import { useAutomationCommand } from "./useAutomationCommand";

export interface AutomationWorkflowEditorProps {
  workflow: AutomationWorkflowDTO | null;
  capabilities: AutomationCapabilitiesDTO;
  onSaved: (workflow: AutomationWorkflowDTO) => void;
  onRun: (run: AutomationRunDTO) => void;
  onDirtyChange?: (dirty: boolean) => void;
}

export function AutomationWorkflowEditor({
  workflow,
  capabilities,
  onSaved,
  onRun,
  onDirtyChange,
}: AutomationWorkflowEditorProps): React.ReactElement {
  const { user, activeOrgId, accessToken } = useCustomerSessionStore();
  const command = useAutomationCommand();
  const [name, setName] = useState(workflow?.name ?? "");
  const [description, setDescription] = useState(workflow?.description ?? "");
  const [businessId, setBusinessId] = useState(workflow?.business_id ?? "");
  const [graph, setGraph] = useState<AutomationGraphDTO>(
    () => workflow?.draft_graph ?? initialAutomationGraph(capabilities),
  );
  const [revision, setRevision] = useState(workflow?.revision ?? null);
  const snapshot = (): string =>
    JSON.stringify({ name, description, businessId, graph });
  const [savedSnapshot, setSavedSnapshot] = useState(snapshot);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [issues, setIssues] = useState<string[]>([]);
  const [lifecycle, setLifecycle] = useState<
    "archive" | "activate" | "pause" | "duplicate" | null
  >(null);
  const [runFormOpen, setRunFormOpen] = useState(false);
  const [reloadConfirm, setReloadConfirm] = useState(false);
  const [facts, setFacts] = useState<unknown>({});
  const dirty = savedSnapshot !== snapshot();
  const canEdit =
    capabilities.permissions.manage && workflow?.status !== "ARCHIVED";
  useUnsavedChangesWarning(dirty);
  useEffect(() => {
    onDirtyChange?.(dirty);
    return () => onDirtyChange?.(false);
  }, [dirty, onDirtyChange]);
  const businesses = usePaginatedQuery<Business>({
    path: "/api/v1/businesses",
    requestOptions: { accessToken, organizationId: activeOrgId },
    enabled: Boolean(user && activeOrgId && canEdit && !workflow),
    initialPageSize: 10,
    defaultSortBy: "created_at",
    defaultSortOrder: "desc",
  });
  const approvals = useQuery({
    queryKey: ["automation-approval-workflows", activeOrgId, user?.id],
    enabled: Boolean(
      user &&
      activeOrgId &&
      canEdit &&
      graph.nodes.some((node) => node.type === "APPROVAL"),
    ),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<ApprovalWorkflowResponseDTO[]>(
          "/api/v1/approvals/workflows",
          { accessToken, organizationId: activeOrgId, signal },
        )
      ).data,
  });
  const availableApprovals = (approvals.data ?? []).filter(
    (candidate) =>
      candidate.is_active &&
      (!candidate.business_id || candidate.business_id === businessId),
  );
  const loadSaved = (saved: AutomationWorkflowDTO): void => {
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
    setError(null);
    onDirtyChange?.(false);
  };
  const checkDraft = (): boolean => {
    const problems = [
      ...(name.trim().length < 2 || name.trim().length > 160
        ? ["Enter a workflow name between two and 160 characters."]
        : []),
      ...(!businessId ? ["Choose a business for this workflow."] : []),
      ...automationGraphIssues(graph, capabilities),
      ...(graph.nodes.some(
        (node) =>
          node.type === "APPROVAL" &&
          typeof node.config.workflow_id === "string" &&
          node.config.workflow_id &&
          (!approvals.isSuccess ||
            !availableApprovals.some(
              (candidate) => candidate.id === node.config.workflow_id,
            )),
      )
        ? [
            "Choose an available approval workflow for this business, or use the default.",
          ]
        : []),
    ];
    setIssues(problems);
    setNotice(null);
    setError(null);
    return problems.length === 0;
  };
  const validate = async (): Promise<void> => {
    if (!checkDraft()) return;
    setBusy(true);
    try {
      await command("/api/v1/automations/validate", graph);
      setNotice(
        "Workflow validation passed. Save the draft before activating changes.",
      );
    } catch (failure) {
      setError(
        automationErrorMessage(
          failure,
          "We couldn't validate this workflow. Review its steps and try again.",
        ),
      );
    } finally {
      setBusy(false);
    }
  };
  const reloadSaved = async (): Promise<void> => {
    if (!workflow || busy) return;
    setBusy(true);
    setError(null);
    try {
      const response = await apiRequest<AutomationWorkflowDTO>(
        `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}`,
        { accessToken, organizationId: activeOrgId },
      );
      loadSaved(response.data);
      onSaved(response.data);
      setReloadConfirm(false);
      setNotice("Saved workflow reloaded.");
    } catch {
      setError(
        "We couldn't reload the saved workflow. Your local changes are still here.",
      );
      setReloadConfirm(false);
    } finally {
      setBusy(false);
    }
  };
  const save = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    if (!canEdit || busy || !checkDraft()) return;
    setBusy(true);
    try {
      const response = await command<AutomationWorkflowDTO>(
        workflow
          ? `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}`
          : "/api/v1/automations/workflows",
        {
          name: name.trim(),
          description: description.trim(),
          graph,
          ...(workflow
            ? { expected_revision: revision }
            : { business_id: businessId }),
        },
        workflow ? "PUT" : "POST",
      );
      loadSaved(response.data);
      setNotice("Workflow draft saved.");
      onSaved(response.data);
    } catch (failure) {
      setError(
        automationErrorMessage(
          failure,
          "We couldn't save this workflow. Your changes are still here; try again.",
        ),
      );
    } finally {
      setBusy(false);
    }
  };
  const changeLifecycle = async (): Promise<void> => {
    if (!workflow || !lifecycle || !canEdit || dirty || busy) return;
    setBusy(true);
    setError(null);
    try {
      const response = await command<AutomationWorkflowDTO>(
        `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}/lifecycle`,
        { action: lifecycle, expected_revision: revision },
      );
      loadSaved(response.data);
      setNotice("Workflow updated.");
      setLifecycle(null);
      onSaved(response.data);
    } catch (failure) {
      setError(
        automationErrorMessage(
          failure,
          "We couldn't update this workflow. Refresh its saved version and try again.",
        ),
      );
      setLifecycle(null);
    } finally {
      setBusy(false);
    }
  };
  const startRun = async (): Promise<void> => {
    if (
      !workflow ||
      !capabilities.permissions.execute ||
      workflow.status !== "ACTIVE" ||
      dirty ||
      busy
    )
      return;
    if (
      !isRecord(facts) ||
      Object.keys(facts).some((key) => !automationFactNames.includes(key))
    ) {
      setError("Provide only the supported run facts shown below.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await command<AutomationRunDTO>(
        `/api/v1/automations/workflows/${encodeURIComponent(workflow.id)}/runs`,
        { facts },
      );
      setRunFormOpen(false);
      setNotice("Workflow run requested.");
      onRun(response.data);
    } catch (failure) {
      setError(
        automationErrorMessage(
          failure,
          "We couldn't start this workflow. Check its status and supplied facts, then try again.",
        ),
      );
    } finally {
      setBusy(false);
    }
  };
  return (
    <section
      className="min-w-0 space-y-4"
      aria-label="Workflow editor"
      data-testid="automation-workflow-editor"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">
            {workflow ? workflow.name : "New workflow"}
          </h2>
          <p className={styles.muted}>
            {workflow
              ? `Saved revision ${revision ?? workflow.revision}. Active revision ${workflow.active_revision ?? "not activated"}.`
              : "Build a draft, validate its paths, then activate when ready."}
          </p>
        </div>
        {workflow && <StatusBadge status={workflow.status} />}
      </div>
      <FormErrorBanner message={error} />
      {notice && (
        <p role="status" className={styles.muted}>
          {notice}
        </p>
      )}
      {issues.length > 0 && (
        <div role="alert" className={styles.panel}>
          <h3 className="font-semibold">Review this workflow</h3>
          <ul className="list-inside list-disc text-sm">
            {issues.map((issue) => (
              <li key={issue}>{issue}</li>
            ))}
          </ul>
        </div>
      )}
      {workflow && workflow.revision !== revision && (
        <p role="status" className={styles.muted}>
          A newer saved revision is available.{" "}
          <button
            type="button"
            className={styles.button}
            disabled={dirty || busy}
            onClick={() => loadSaved(workflow)}
          >
            Reload saved draft
          </button>
          {dirty && " Save or discard your local changes before reloading."}
        </p>
      )}
      <form
        onSubmit={(event) => void save(event)}
        className="min-w-0 space-y-4"
        aria-busy={busy}
      >
        <fieldset
          disabled={!canEdit || busy}
          className="grid min-w-0 gap-4 sm:grid-cols-2"
        >
          <FormField
            id="automation-workflow-name"
            label="Workflow name"
            required
          >
            <input
              id="automation-workflow-name"
              className={styles.input}
              value={name}
              minLength={2}
              maxLength={160}
              required
              onChange={(event) => setName(event.target.value)}
            />
          </FormField>
          <FormField
            id="automation-workflow-business"
            label="Business"
            required
            helperText="Business scope is fixed after creation."
          >
            <select
              id="automation-workflow-business"
              className={styles.input}
              value={businessId}
              disabled={
                Boolean(workflow) ||
                businesses.isLoading ||
                Boolean(businesses.error)
              }
              required
              onChange={(event) => {
                const id = event.target.value;
                setBusinessId(id);
                setGraph((previous) => ({
                  ...previous,
                  nodes: previous.nodes.map((node) =>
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
            >
              <option value="">Choose a business</option>
              {businessId &&
                !businesses.items.some(
                  (business) => business.id === businessId,
                ) && <option value={businessId}>Saved business</option>}
              {businesses.items.map((business) => (
                <option key={business.id} value={business.id}>
                  {business.name}
                </option>
              ))}
            </select>
          </FormField>
          <div className="sm:col-span-2">
            <FormField id="automation-workflow-description" label="Description">
              <textarea
                id="automation-workflow-description"
                className={styles.input}
                value={description}
                maxLength={1000}
                rows={2}
                onChange={(event) => setDescription(event.target.value)}
              />
            </FormField>
          </div>
        </fieldset>
        {canEdit && !workflow && (
          <section className="space-y-2" aria-label="Business choices">
            <SearchInput
              value={businesses.table.search.query}
              onChange={businesses.table.search.setQuery}
              ariaLabel="Search businesses"
              placeholder="Find a business for this workflow..."
            />
            <Pagination
              page={businesses.pagination.page}
              pageSize={businesses.pagination.page_size}
              totalItems={businesses.pagination.total_items}
              totalPages={businesses.pagination.total_pages}
              hasNext={businesses.pagination.has_next}
              hasPrevious={businesses.pagination.has_previous}
              onPageChange={businesses.table.pagination.setPage}
              onPageSizeChange={businesses.table.pagination.setPageSize}
            />
          </section>
        )}
        {businesses.error && canEdit && (
          <p role="status" className={styles.muted}>
            We couldn't load business choices.{" "}
            <button
              type="button"
              className={styles.button}
              onClick={businesses.refetch}
            >
              Retry business choices
            </button>
          </p>
        )}
        {approvals.isError && (
          <p role="status" className={styles.muted}>
            Approval workflow choices could not be loaded. The default approval
            workflow remains selected unless you have already chosen another.
          </p>
        )}
        <AutomationGraphEditor
          graph={graph}
          businessId={businessId}
          capabilities={capabilities}
          onChange={(next) => {
            setGraph(next);
            setNotice(null);
          }}
          disabled={!canEdit || busy}
          approvalWorkflows={availableApprovals}
          approvalChoicesKnown={approvals.isSuccess}
        />
        {canEdit && (
          <div className="flex flex-wrap gap-2">
            <FormSubmitButton label="Save draft" isSubmitting={busy} />
            <Button
              variant="outline"
              size="sm"
              loading={busy}
              loadingLabel="Validating"
              onClick={() => void validate()}
              icon={<CheckCircle2 />}
            >
              Validate workflow
            </Button>
            {dirty && (
              <span className={`${styles.muted} self-center`}>
                Unsaved changes
              </span>
            )}
          </div>
        )}
      </form>
      {workflow && (
        <div className="flex flex-wrap gap-2" aria-label="Workflow actions">
          {canEdit && (
            <Button
              variant="outline"
              size="sm"
              loading={busy}
              loadingLabel="Reloading"
              onClick={() => (dirty ? setReloadConfirm(true) : void reloadSaved())}
              icon={<RefreshCw />}
            >
              Reload saved draft
            </Button>
          )}
          {canEdit && (
            <>
              {workflow.status !== "ACTIVE" && (
                <button
                  type="button"
                  className={styles.button}
                  disabled={dirty || busy}
                  onClick={() => setLifecycle("activate")}
                >
                  Activate workflow
                </button>
              )}
              {workflow.status === "ACTIVE" && (
                <button
                  type="button"
                  className={styles.button}
                  disabled={dirty || busy}
                  onClick={() => setLifecycle("pause")}
                >
                  Pause workflow
                </button>
              )}
              <button
                type="button"
                className={styles.button}
                disabled={dirty || busy}
                onClick={() => setLifecycle("duplicate")}
              >
                Duplicate workflow
              </button>
              <button
                type="button"
                className={styles.button}
                disabled={dirty || busy}
                onClick={() => setLifecycle("archive")}
              >
                Archive workflow
              </button>
            </>
          )}
          {capabilities.permissions.execute && (
            <button
              type="button"
              className={styles.primary}
              disabled={workflow.status !== "ACTIVE" || dirty || busy}
              onClick={() => setRunFormOpen((value) => !value)}
            >
              Run workflow
            </button>
          )}
        </div>
      )}
      {runFormOpen && capabilities.permissions.execute && (
        <section
          className={`${styles.panel} space-y-3`}
          aria-label="Run workflow facts"
        >
          <h3 className="font-semibold">Run facts</h3>
          <p className={styles.muted}>
            Provide values needed by the trigger and condition rules. Actions
            use the literal data saved in this workflow.
          </p>
          <p className={`${styles.muted} break-words`}>
            Supported fact names: {automationFactNames.join(", ")}.
          </p>
          <AutomationLiteralEditor
            label="Run facts"
            value={facts}
            onChange={setFacts}
            disabled={busy}
          />
          <Button
            loading={busy}
            loadingLabel="Starting run"
            onClick={() => void startRun()}
            icon={<Play />}
          >
            Start run
          </Button>
        </section>
      )}
      <ConfirmDialog
        open={reloadConfirm}
        title="Reload the saved workflow?"
        description="Local changes will be discarded only after the saved workflow has loaded successfully."
        confirmLabel="Reload saved workflow"
        busy={busy}
        onCancel={() => setReloadConfirm(false)}
        onConfirm={() => void reloadSaved()}
      />
      <ConfirmDialog
        open={Boolean(lifecycle)}
        title={
          lifecycle === "activate"
            ? "Activate this workflow?"
            : lifecycle === "archive"
              ? "Archive this workflow?"
              : lifecycle === "duplicate"
                ? "Duplicate this workflow?"
                : "Pause this workflow?"
        }
        description={
          lifecycle === "activate"
            ? "The saved revision will become available for execution. Review its actions and business scope first."
            : lifecycle === "archive"
              ? "This workflow will be archived. Existing execution history remains available."
              : lifecycle === "duplicate"
                ? "A separate draft will be created from the saved workflow."
                : "New executions will be paused. Existing runs have separate run controls."
        }
        confirmLabel="Confirm workflow change"
        busy={busy}
        onCancel={() => setLifecycle(null)}
        onConfirm={() => void changeLifecycle()}
      />
    </section>
  );
}
