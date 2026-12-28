"use client";

import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationNodeDTO,
  AutomationNodeType,
} from "@socion/ts-types";
import { FormField } from "@socion/ui";
import React, { useId, useState } from "react";
import { AutomationLiteralEditor } from "./AutomationLiteralEditor";
import {
  actionPayload,
  automationFactNames,
  automationLeadStatuses,
  automationNodeTypes,
  conditionOperators,
  isRecord,
  nodeConfig,
} from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";

export interface AutomationGraphEditorProps {
  graph: AutomationGraphDTO;
  onChange: (graph: AutomationGraphDTO) => void;
  capabilities: AutomationCapabilitiesDTO;
  disabled?: boolean;
  approvalWorkflows?: { id: string; name: string }[];
  approvalChoicesKnown?: boolean;
  businessId?: string;
}
const operatorLabels: Record<string, string> = {
  eq: "Equals",
  ne: "Does not equal",
  in: "Is in a list",
  gt: "Greater than",
  gte: "At least",
  lt: "Less than",
  lte: "At most",
  exists: "Has a value",
};

export function AutomationGraphEditor({
  graph,
  onChange,
  capabilities,
  disabled = false,
  approvalWorkflows = [],
  approvalChoicesKnown = true,
  businessId,
}: AutomationGraphEditorProps): React.ReactElement {
  const prefix = useId();
  const [selectedId, setSelectedId] = useState(graph.nodes[0]?.id ?? "");
  const [addType, setAddType] = useState<AutomationNodeType>("ACTION");
  const selected =
    graph.nodes.find((node) => node.id === selectedId) ?? graph.nodes[0];
  const scopedConfig = (type: AutomationNodeType): Record<string, unknown> => {
    const next = nodeConfig(type, capabilities);
    if (
      businessId &&
      ["create_campaign", "generate_copy", "schedule_content"].includes(
        String(next.action),
      )
    )
      next.payload = {
        ...(isRecord(next.payload) ? next.payload : {}),
        business_id: businessId,
      };
    return next;
  };
  const patch = (update: Partial<AutomationNodeDTO>): void => {
    if (selected)
      onChange({
        ...graph,
        nodes: graph.nodes.map((node) =>
          node.id === selected.id ? { ...node, ...update } : node,
        ),
      });
  };
  const config = (key: string, value: unknown): void => {
    if (selected) patch({ config: { ...selected.config, [key]: value } });
  };
  const edge = (
    key: "next" | "on_true" | "on_false" | "on_failure",
    label: string,
  ): React.ReactElement => (
    <FormField id={`${prefix}-${key}`} label={label}>
      <select
        id={`${prefix}-${key}`}
        className={styles.input}
        value={selected?.[key] ?? ""}
        onChange={(event) => {
          if (!selected) return;
          const next = { ...selected };
          delete next[key];
          if (event.target.value) next[key] = event.target.value;
          onChange({
            ...graph,
            nodes: graph.nodes.map((node) =>
              node.id === selected.id ? next : node,
            ),
          });
        }}
      >
        <option value="">
          {key === "on_failure" ? "Stop with a failure" : "Choose a step"}
        </option>
        {graph.nodes
          .filter((node) => node.id !== selected?.id)
          .map((node) => (
            <option key={node.id} value={node.id}>
              {node.label || node.type}
            </option>
          ))}
      </select>
    </FormField>
  );
  const rules =
    selected && Array.isArray(selected.config.rules)
      ? selected.config.rules.filter(isRecord)
      : [];
  const payload =
    selected && isRecord(selected.config.payload)
      ? selected.config.payload
      : {};
  const fixedBusiness =
    selected?.type === "ACTION" &&
    businessId &&
    ["create_campaign", "generate_copy", "schedule_content"].includes(
      String(selected.config.action),
    );
  const contactAction = selected?.config.action === "update_contact";
  const eventTarget = contactAction
    ? { key: "contact_id", token: "$event.contact_id", label: "Contact" }
    : selected?.config.action === "create_task"
      ? { key: "campaign_id", token: "$event.campaign_id", label: "Campaign" }
      : null;
  const targetFromEvent = Boolean(
    eventTarget && payload[eventTarget.key] === eventTarget.token,
  );
  const savedApprovalId =
    selected?.type === "APPROVAL" &&
    typeof selected.config.workflow_id === "string"
      ? selected.config.workflow_id
      : "";
  const missingApprovalChoice = Boolean(
    savedApprovalId &&
    !approvalWorkflows.some((workflow) => workflow.id === savedApprovalId),
  );
  return (
    <section aria-label="Workflow visual builder" className="min-w-0 space-y-4">
      <div className="grid min-w-0 gap-4 sm:grid-cols-2">
        <FormField
          id={`${prefix}-trigger`}
          label="Trigger"
          helperText="Only available triggers can start a workflow."
        >
          <select
            id={`${prefix}-trigger`}
            className={styles.input}
            value={graph.trigger}
            disabled={disabled}
            onChange={(event) =>
              onChange({
                ...graph,
                trigger: event.target.value,
                nodes: graph.nodes.map((node) =>
                  node.type === "TRIGGER" && event.target.value !== "schedule"
                    ? { ...node, config: {} }
                    : node,
                ),
              })
            }
          >
            <option value="">Choose a trigger</option>
            {capabilities.triggers.map((trigger) => (
              <option
                key={trigger.key}
                value={trigger.key}
                disabled={!trigger.available}
              >
                {trigger.label}
                {trigger.available ? "" : " — unavailable"}
              </option>
            ))}
          </select>
        </FormField>
        {!disabled && (
          <div className="flex min-w-0 flex-wrap items-end gap-2">
            <label className="min-w-0 flex-1 text-sm">
              <span>Add step type</span>
              <select
                aria-label="Add step type"
                className={styles.input}
                value={addType}
                onChange={(event) =>
                  setAddType(event.target.value as AutomationNodeType)
                }
              >
                {automationNodeTypes.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className={styles.button}
              disabled={graph.nodes.length >= capabilities.limits.max_nodes}
              onClick={() => {
                const id = `step_${crypto.randomUUID().replaceAll("-", "")}`;
                const terminal = graph.nodes.find(
                  (node) => node.type === "COMPLETE",
                )?.id;
                const node: AutomationNodeDTO = {
                  id,
                  type: addType,
                  label: `${addType.charAt(0)}${addType.slice(1).toLowerCase()} step`,
                  config: scopedConfig(addType),
                  ...(["TRIGGER", "ACTION", "DELAY", "APPROVAL"].includes(
                    addType,
                  ) && terminal
                    ? { next: terminal }
                    : {}),
                };
                onChange({ ...graph, nodes: [...graph.nodes, node] });
                setSelectedId(id);
              }}
            >
              Add step
            </button>
          </div>
        )}
      </div>
      {capabilities.triggers
        .filter((trigger) => !trigger.available)
        .map((trigger) => (
          <p className={styles.muted} key={trigger.key}>
            {trigger.label}:{" "}
            {trigger.reason ||
              "This trigger is not available in this workspace."}
          </p>
        ))}
      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        <div className={styles.panel}>
          <h3 className="text-base font-semibold">Workflow steps</h3>
          <p className={`${styles.muted} mb-4`}>
            Select a step to configure its action and destinations. Branch
            labels show the execution path.
          </p>
          <ol className="space-y-3" aria-label="Workflow steps">
            {graph.nodes.map((node, index) => (
              <li key={node.id} className="min-w-0">
                <button
                  type="button"
                  className={`${styles.button} w-full justify-start text-left ${selected?.id === node.id ? "border-[var(--socion-primary)] bg-[var(--socion-surface-hover)]" : ""}`}
                  aria-label={`Edit ${node.label || node.type}`}
                  aria-pressed={selected?.id === node.id}
                  onClick={() => setSelectedId(node.id)}
                >
                  <span aria-hidden="true">{index + 1}.</span>
                  <span className="min-w-0 break-words">
                    <span className="block">
                      {node.label || "Unnamed step"}
                    </span>
                    <span className="text-xs font-normal">{node.type}</span>
                  </span>
                </button>
                <ul
                  className="ml-4 space-y-1 border-l border-[var(--socion-border)] pl-3 text-sm text-[var(--socion-text-secondary)]"
                  aria-label={`${node.label || node.type} connections`}
                >
                  {(
                    [
                      ["next", "Next"],
                      ["on_true", "On match"],
                      ["on_false", "Otherwise"],
                      ["on_failure", "On failure"],
                    ] as const
                  )
                    .filter(([key]) => node[key])
                    .map(([key, label]) => (
                      <li key={key}>
                        {label} →{" "}
                        {graph.nodes.find((target) => target.id === node[key])
                          ?.label || "Missing step"}
                      </li>
                    ))}
                  {["COMPLETE", "FAIL"].includes(node.type) && (
                    <li>End of this path</li>
                  )}
                </ul>
              </li>
            ))}
          </ol>
        </div>
        {selected && (
          <fieldset
            className={`${styles.panel} min-w-0 space-y-4`}
            disabled={disabled}
          >
            <legend className="px-1 text-base font-semibold">
              Step configuration
            </legend>
            <FormField id={`${prefix}-label`} label="Step label" required>
              <input
                id={`${prefix}-label`}
                className={styles.input}
                value={selected.label}
                maxLength={120}
                onChange={(event) => patch({ label: event.target.value })}
              />
            </FormField>
            <FormField id={`${prefix}-type`} label="Step type">
              <select
                id={`${prefix}-type`}
                className={styles.input}
                value={selected.type}
                onChange={(event) => {
                  const type = event.target.value as AutomationNodeType;
                  const next: AutomationNodeDTO = {
                    id: selected.id,
                    label: selected.label,
                    type,
                    config: scopedConfig(type),
                  };
                  onChange({
                    ...graph,
                    nodes: graph.nodes.map((node) =>
                      node.id === selected.id ? next : node,
                    ),
                  });
                }}
              >
                {automationNodeTypes.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </FormField>
            {selected.type === "TRIGGER" && graph.trigger === "schedule" && (
              <FormField
                id={`${prefix}-schedule`}
                label="Scheduled start"
                required
                helperText="The date is entered in your local time and saved with its time zone."
              >
                <input
                  id={`${prefix}-schedule`}
                  type="datetime-local"
                  required
                  className={styles.input}
                  value={
                    typeof selected.config.scheduled_at === "string" &&
                    Number.isFinite(Date.parse(selected.config.scheduled_at))
                      ? new Date(
                          Date.parse(selected.config.scheduled_at) -
                            new Date(
                              selected.config.scheduled_at,
                            ).getTimezoneOffset() *
                              60000,
                        )
                          .toISOString()
                          .slice(0, 16)
                      : ""
                  }
                  onChange={(event) => {
                    const next = { ...selected.config };
                    delete next.scheduled_at;
                    if (event.target.value)
                      next.scheduled_at = new Date(
                        event.target.value,
                      ).toISOString();
                    patch({ config: next });
                  }}
                />
              </FormField>
            )}
            {selected.type === "ACTION" && (
              <>
                <FormField id={`${prefix}-action`} label="Action">
                  <select
                    id={`${prefix}-action`}
                    className={styles.input}
                    value={
                      typeof selected.config.action === "string"
                        ? selected.config.action
                        : ""
                    }
                    onChange={(event) =>
                      patch({
                        config: {
                          action: event.target.value,
                          payload: {
                            ...actionPayload(event.target.value),
                            ...([
                              "create_campaign",
                              "generate_copy",
                              "schedule_content",
                            ].includes(event.target.value) && businessId
                              ? { business_id: businessId }
                              : {}),
                          },
                        },
                      })
                    }
                  >
                    <option value="">Choose an action</option>
                    {capabilities.actions.map((action) => (
                      <option
                        key={action.key}
                        value={action.key}
                        disabled={!action.available}
                      >
                        {action.label}
                        {action.available ? "" : " — unavailable"}
                      </option>
                    ))}
                  </select>
                </FormField>
                {capabilities.actions
                  .filter((action) => !action.available)
                  .map((action) => (
                    <p key={action.key} className={styles.muted}>
                      {action.label}:{" "}
                      {action.reason ||
                        "This action is not available in this workspace."}
                    </p>
                  ))}
                {contactAction && (
                  <FormField id={`${prefix}-lead-status`} label="Lead status">
                    <select
                      id={`${prefix}-lead-status`}
                      className={styles.input}
                      value={
                        typeof payload.lead_status === "string"
                          ? payload.lead_status
                          : "NONE"
                      }
                      onChange={(event) =>
                        config("payload", {
                          ...payload,
                          lead_status: event.target.value,
                        })
                      }
                    >
                      {automationLeadStatuses.map((status) => (
                        <option key={status} value={status}>
                          {status.replaceAll("_", " ")}
                        </option>
                      ))}
                    </select>
                  </FormField>
                )}
                {fixedBusiness && (
                  <p className={styles.muted}>
                    This action uses the business selected for the workflow.
                  </p>
                )}
                {eventTarget && (
                  <>
                    <FormField
                      id={`${prefix}-target-source`}
                      label={`${eventTarget.label} source`}
                    >
                      <select
                        id={`${prefix}-target-source`}
                        className={styles.input}
                        value={targetFromEvent ? "event" : "specific"}
                        onChange={(event) =>
                          config("payload", {
                            ...payload,
                            [eventTarget.key]:
                              event.target.value === "event"
                                ? eventTarget.token
                                : "",
                          })
                        }
                      >
                        <option value="specific">
                          Specific {eventTarget.label.toLowerCase()}
                        </option>
                        <option value="event">From the triggering event</option>
                      </select>
                    </FormField>
                    {targetFromEvent ? (
                      <p className={styles.muted}>
                        Uses the {eventTarget.label.toLowerCase()} attached to
                        the triggering event. The action stops safely if that
                        record is missing.
                      </p>
                    ) : (
                      <FormField
                        id={`${prefix}-target-id`}
                        label={`${eventTarget.label} identifier`}
                        required
                      >
                        <input
                          id={`${prefix}-target-id`}
                          className={styles.input}
                          value={
                            typeof payload[eventTarget.key] === "string"
                              ? (payload[eventTarget.key] as string)
                              : ""
                          }
                          onChange={(event) =>
                            config("payload", {
                              ...payload,
                              [eventTarget.key]: event.target.value,
                            })
                          }
                        />
                      </FormField>
                    )}
                  </>
                )}
                <AutomationLiteralEditor
                  label="Action data"
                  value={
                    isRecord(selected.config.payload)
                      ? Object.fromEntries(
                          Object.entries(payload).filter(
                            ([key]) =>
                              !(fixedBusiness && key === "business_id") &&
                              !(contactAction && key === "lead_status") &&
                              key !== eventTarget?.key,
                          ),
                        )
                      : (selected.config.payload ?? {})
                  }
                  onChange={(value) =>
                    config(
                      "payload",
                      isRecord(value)
                        ? {
                            ...value,
                            ...(fixedBusiness
                              ? { business_id: businessId }
                              : {}),
                            ...(contactAction
                              ? {
                                  lead_status:
                                    typeof payload.lead_status === "string"
                                      ? payload.lead_status
                                      : "NONE",
                                }
                              : {}),
                            ...(eventTarget
                              ? {
                                  [eventTarget.key]:
                                    payload[eventTarget.key] ?? "",
                                }
                              : {}),
                          }
                        : value,
                    )
                  }
                  disabled={disabled}
                />
              </>
            )}
            {selected.type === "DELAY" && (
              <FormField
                id={`${prefix}-delay`}
                label="Wait time (seconds)"
                helperText="Between one second and 30 days."
              >
                <input
                  id={`${prefix}-delay`}
                  className={styles.input}
                  type="number"
                  min={1}
                  max={2592000}
                  value={
                    typeof selected.config.seconds === "number" &&
                    Number.isFinite(selected.config.seconds)
                      ? selected.config.seconds
                      : ""
                  }
                  onChange={(event) =>
                    config("seconds", event.target.valueAsNumber)
                  }
                />
              </FormField>
            )}
            {selected.type === "APPROVAL" && (
              <FormField id={`${prefix}-approval`} label="Approval workflow">
                <select
                  id={`${prefix}-approval`}
                  className={styles.input}
                  value={
                    typeof selected.config.workflow_id === "string"
                      ? selected.config.workflow_id
                      : ""
                  }
                  onChange={(event) => {
                    const next = { ...selected.config };
                    delete next.workflow_id;
                    if (event.target.value)
                      next.workflow_id = event.target.value;
                    patch({ config: next });
                  }}
                >
                  <option value="">Use the default approval workflow</option>
                  {missingApprovalChoice && (
                    <option value={savedApprovalId} disabled>
                      {approvalChoicesKnown
                        ? "Saved approval workflow (unavailable)"
                        : "Saved approval workflow"}
                    </option>
                  )}
                  {approvalWorkflows.map((workflow) => (
                    <option key={workflow.id} value={workflow.id}>
                      {workflow.name}
                    </option>
                  ))}
                </select>
                {missingApprovalChoice && approvalChoicesKnown && (
                  <p role="status" className={styles.muted}>
                    The saved approval workflow is unavailable for this
                    business. Choose the default or an available workflow.
                  </p>
                )}
              </FormField>
            )}
            {selected.type === "CONDITION" && (
              <>
                <FormField id={`${prefix}-mode`} label="Match rules">
                  <select
                    id={`${prefix}-mode`}
                    className={styles.input}
                    value={selected.config.mode === "any" ? "any" : "all"}
                    onChange={(event) => config("mode", event.target.value)}
                  >
                    <option value="all">All rules must match</option>
                    <option value="any">Any rule may match</option>
                  </select>
                </FormField>
                {rules.map((rule, index) => (
                  <fieldset
                    key={index}
                    className="min-w-0 space-y-2 border-b border-[var(--socion-border)] pb-3"
                  >
                    <legend className="text-sm font-semibold">
                      Rule {index + 1}
                    </legend>
                    <label className="block text-sm">
                      <span>Fact name</span>
                      <input
                        aria-label={`Rule ${index + 1} fact name`}
                        list={`${prefix}-facts`}
                        className={styles.input}
                        value={typeof rule.field === "string" ? rule.field : ""}
                        onChange={(event) =>
                          config(
                            "rules",
                            rules.map((item, ruleIndex) =>
                              ruleIndex === index
                                ? { ...item, field: event.target.value }
                                : item,
                            ),
                          )
                        }
                      />
                    </label>
                    <label className="block text-sm">
                      <span>Comparison</span>
                      <select
                        aria-label={`Rule ${index + 1} comparison`}
                        className={styles.input}
                        value={
                          typeof rule.operator === "string"
                            ? rule.operator
                            : "eq"
                        }
                        onChange={(event) =>
                          config(
                            "rules",
                            rules.map((item, ruleIndex) =>
                              ruleIndex === index
                                ? { ...item, operator: event.target.value }
                                : item,
                            ),
                          )
                        }
                      >
                        {conditionOperators.map((operator) => (
                          <option key={operator} value={operator}>
                            {operatorLabels[operator]}
                          </option>
                        ))}
                      </select>
                    </label>
                    {rule.operator !== "exists" && (
                      <AutomationLiteralEditor
                        label={`Rule ${index + 1} comparison`}
                        value={rule.value ?? ""}
                        disabled={disabled}
                        onChange={(value) =>
                          config(
                            "rules",
                            rules.map((item, ruleIndex) =>
                              ruleIndex === index ? { ...item, value } : item,
                            ),
                          )
                        }
                      />
                    )}
                    <button
                      type="button"
                      className={styles.button}
                      onClick={() =>
                        config(
                          "rules",
                          rules.filter((_, ruleIndex) => ruleIndex !== index),
                        )
                      }
                    >
                      Remove rule {index + 1}
                    </button>
                  </fieldset>
                ))}
                <button
                  type="button"
                  className={styles.button}
                  onClick={() =>
                    config("rules", [
                      ...rules,
                      { field: "", operator: "eq", value: "" },
                    ])
                  }
                >
                  Add rule
                </button>
                <datalist id={`${prefix}-facts`}>
                  {automationFactNames.map((field) => (
                    <option key={field} value={field} />
                  ))}
                </datalist>
                {edge("on_true", "On match")}
                {edge("on_false", "Otherwise")}
              </>
            )}
            {!["CONDITION", "COMPLETE", "FAIL"].includes(selected.type) &&
              edge("next", "Next step")}
            {!["CONDITION", "COMPLETE", "FAIL"].includes(selected.type) &&
              edge("on_failure", "On failure")}
            {["COMPLETE", "FAIL"].includes(selected.type) && (
              <p className={styles.muted}>
                {selected.type === "COMPLETE"
                  ? "This path ends successfully."
                  : "This path stops and records a failure."}
              </p>
            )}
            {!disabled && (
              <button
                type="button"
                className={styles.button}
                onClick={() => {
                  onChange({
                    ...graph,
                    nodes: graph.nodes
                      .filter((node) => node.id !== selected.id)
                      .map((node) => {
                        const next = { ...node };
                        for (const key of [
                          "next",
                          "on_true",
                          "on_false",
                          "on_failure",
                        ] as const)
                          if (next[key] === selected.id) delete next[key];
                        return next;
                      }),
                  });
                  setSelectedId("");
                }}
              >
                Remove step
              </button>
            )}
          </fieldset>
        )}
      </div>
    </section>
  );
}
