import React, { useState } from "react";
import { Text, View } from "react-native";
import * as Crypto from "expo-crypto";
import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationNodeDTO,
  AutomationNodeType,
} from "@damco/ts-types";
import {
  nativeTokens as tokens,
  useNativeTheme,
} from "../../theme/nativeTheme";
import {
  actionPayload,
  configFor,
  factNames,
  isRecord,
  nodeTypes,
  operators,
  removeNode,
} from "./automationModel";
import {
  NativeButton,
  NativeChoice,
  NativeField,
  NativeMessage,
} from "./NativeAutomationControls";
import { NativeLiteralEditor } from "./NativeLiteralEditor";

export function MobileGraphEditor({
  graph,
  onChange,
  capabilities,
  businessId,
  disabled,
  approvals,
}: {
  graph: AutomationGraphDTO;
  onChange: (graph: AutomationGraphDTO) => void;
  capabilities: AutomationCapabilitiesDTO;
  businessId: string;
  disabled: boolean;
  approvals: { id: string; name: string }[];
}) {
  const { colors } = useNativeTheme();
  const [selectedId, setSelectedId] = useState(graph.nodes[0]?.id ?? "");
  const [newType, setNewType] = useState<AutomationNodeType>("ACTION");
  const selected =
    graph.nodes.find((node) => node.id === selectedId) ?? graph.nodes[0];
  const patch = (next: Partial<AutomationNodeDTO>): void => {
    if (selected)
      onChange({
        ...graph,
        nodes: graph.nodes.map((node) =>
          node.id === selected.id ? { ...node, ...next } : node,
        ),
      });
  };
  const updateConfig = (key: string, value: unknown): void => {
    if (selected) patch({ config: { ...selected.config, [key]: value } });
  };
  const destination = (
    edge: "next" | "on_true" | "on_false" | "on_failure",
    label: string,
  ) => (
    <NativeChoice
      label={label}
      value={selected?.[edge] ?? ""}
      disabled={disabled}
      options={[
        {
          value: "",
          label: edge === "on_failure" ? "Stop with failure" : "Choose a step",
        },
        ...graph.nodes
          .filter((node) => node.id !== selected?.id)
          .map((node) => ({ value: node.id, label: node.label || node.type })),
      ]}
      onChange={(value) => {
        if (!selected) return;
        const next = { ...selected };
        delete next[edge];
        if (value) next[edge] = value;
        patch(next);
      }}
    />
  );
  const payloadFor = (action: string): Record<string, unknown> => ({
    ...actionPayload(action),
    ...(["create_campaign", "generate_copy", "schedule_content"].includes(
      action,
    ) && businessId
      ? { business_id: businessId }
      : {}),
  });
  const rules =
    selected && Array.isArray(selected.config.rules)
      ? selected.config.rules.filter(isRecord)
      : [];
  const payload =
    selected && isRecord(selected.config.payload)
      ? selected.config.payload
      : {};
  const action =
    typeof selected?.config.action === "string" ? selected.config.action : "";
  const targetField =
    action === "update_contact"
      ? "contact_id"
      : action === "create_task"
        ? "campaign_id"
        : null;
  const targetLabel = targetField === "contact_id" ? "Contact" : "Campaign";
  const eventTarget = targetField ? `$event.${targetField}` : "";
  return (
    <View style={{ gap: tokens.space.lg }}>
      <NativeChoice
        label="Workflow trigger"
        value={graph.trigger}
        disabled={disabled}
        options={capabilities.triggers.map((trigger) => ({
          value: trigger.key,
          label: `${trigger.label}${trigger.available ? "" : " — unavailable"}`,
          disabled: !trigger.available,
        }))}
        onChange={(trigger) =>
          onChange({
            ...graph,
            trigger,
            nodes: graph.nodes.map((node) =>
              node.type === "TRIGGER" && trigger !== "schedule"
                ? { ...node, config: {} }
                : node,
            ),
          })
        }
      />
      {capabilities.triggers
        .filter((trigger) => !trigger.available)
        .map((trigger) => (
          <NativeMessage
            key={trigger.key}
            message={`${trigger.label}: ${trigger.reason || "Unavailable in this workspace."}`}
          />
        ))}
      <Text
        accessibilityRole="header"
        style={{
          color: colors.text,
          fontSize: tokens.font.section,
          fontWeight: tokens.weight.medium,
        }}
      >
        Workflow steps
      </Text>
      {graph.nodes.map((node, index) => (
        <View key={node.id} style={{ gap: tokens.space.xs }}>
          <NativeButton
            label={`${index + 1}. ${node.label} · ${node.type}`}
            selected={node.id === selected?.id}
            onPress={() => setSelectedId(node.id)}
          />
          <NativeMessage
            message={
              node.type === "CONDITION"
                ? `On match → ${graph.nodes.find((next) => next.id === node.on_true)?.label || "Choose a step"}; otherwise → ${graph.nodes.find((next) => next.id === node.on_false)?.label || "Choose a step"}`
                : ["COMPLETE", "FAIL"].includes(node.type)
                  ? "End of this path"
                  : `Next → ${graph.nodes.find((next) => next.id === node.next)?.label || "Choose a step"}`
            }
          />
        </View>
      ))}
      {!disabled && (
        <>
          <NativeChoice
            label="Add step type"
            value={newType}
            options={nodeTypes.map((type) => ({ value: type, label: type }))}
            onChange={(type) => setNewType(type as AutomationNodeType)}
          />
          <NativeButton
            label="Add step"
            disabled={graph.nodes.length >= capabilities.limits.max_nodes}
            onPress={() => {
              const id = `step_${Crypto.randomUUID().replaceAll("-", "")}`;
              const terminal = graph.nodes.find(
                (node) => node.type === "COMPLETE",
              );
              const config = configFor(newType, capabilities);
              if (newType === "ACTION" && typeof config.action === "string")
                config.payload = payloadFor(config.action);
              const node: AutomationNodeDTO = {
                id,
                type: newType,
                label: `${newType.charAt(0)}${newType.slice(1).toLowerCase()} step`,
                config,
                ...(!["CONDITION", "COMPLETE", "FAIL"].includes(newType) &&
                terminal
                  ? { next: terminal.id }
                  : {}),
              };
              onChange({ ...graph, nodes: [...graph.nodes, node] });
              setSelectedId(id);
            }}
          />
        </>
      )}
      {selected && (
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
              fontWeight: tokens.weight.medium,
            }}
          >
            Step configuration
          </Text>
          <NativeField
            label="Step label"
            value={selected.label}
            disabled={disabled}
            maxLength={120}
            onChange={(label) => patch({ label })}
          />
          <NativeChoice
            label="Step type"
            value={selected.type}
            disabled={disabled}
            options={nodeTypes.map((type) => ({ value: type, label: type }))}
            onChange={(type) => {
              const nodeType = type as AutomationNodeType;
              patch({
                type: nodeType,
                config: configFor(nodeType, capabilities),
                next: undefined,
                on_true: undefined,
                on_false: undefined,
                on_failure: undefined,
              });
            }}
          />
          {selected.type === "TRIGGER" && graph.trigger === "schedule" && (
            <>
              <NativeField
                label="Scheduled start with time zone"
                value={
                  typeof selected.config.scheduled_at === "string"
                    ? selected.config.scheduled_at
                    : ""
                }
                disabled={disabled}
                onChange={(value) => updateConfig("scheduled_at", value)}
              />
              <NativeMessage message="Use a date and time with its time zone, such as 2026-12-02T09:00:00+05:30." />
            </>
          )}
          {selected.type === "ACTION" && (
            <>
              <NativeChoice
                label="Action"
                value={
                  typeof selected.config.action === "string"
                    ? selected.config.action
                    : ""
                }
                disabled={disabled}
                options={capabilities.actions.map((action) => ({
                  value: action.key,
                  label: `${action.label}${action.available ? "" : " — unavailable"}`,
                  disabled: !action.available,
                }))}
                onChange={(action) =>
                  patch({ config: { action, payload: payloadFor(action) } })
                }
              />
              {capabilities.actions
                .filter((action) => !action.available)
                .map((action) => (
                  <NativeMessage
                    key={action.key}
                    message={`${action.label}: ${action.reason || "Unavailable in this workspace."}`}
                  />
                ))}
              {targetField && (
                <>
                  <NativeChoice
                    label={`${targetLabel} source`}
                    value={
                      payload[targetField] === eventTarget
                        ? "event"
                        : "specific"
                    }
                    disabled={disabled}
                    options={[
                      { value: "event", label: "From the triggering event" },
                      {
                        value: "specific",
                        label: `Specific ${targetLabel.toLowerCase()}`,
                      },
                    ]}
                    onChange={(source) =>
                      updateConfig("payload", {
                        ...payload,
                        [targetField]: source === "event" ? eventTarget : "",
                      })
                    }
                  />
                  {payload[targetField] !== eventTarget && (
                    <NativeField
                      label={`${targetLabel} reference`}
                      value={
                        typeof payload[targetField] === "string"
                          ? payload[targetField]
                          : ""
                      }
                      disabled={disabled}
                      onChange={(reference) =>
                        updateConfig("payload", {
                          ...payload,
                          [targetField]: reference,
                        })
                      }
                    />
                  )}
                </>
              )}
              {action === "update_contact" && (
                <NativeChoice
                  label="Lead status"
                  value={
                    typeof payload.lead_status === "string"
                      ? payload.lead_status
                      : "NONE"
                  }
                  disabled={disabled}
                  options={[
                    "NONE",
                    "POTENTIAL_LEAD",
                    "QUALIFIED_LEAD",
                    "CONVERTED",
                    "NOT_A_LEAD",
                  ].map((status) => ({
                    value: status,
                    label: status.replaceAll("_", " "),
                  }))}
                  onChange={(lead_status) =>
                    updateConfig("payload", { ...payload, lead_status })
                  }
                />
              )}
              <NativeLiteralEditor
                label="Action data"
                value={Object.fromEntries(
                  Object.entries(payload).filter(
                    ([key]) =>
                      key !== targetField &&
                      !(action === "update_contact" && key === "lead_status"),
                  ),
                )}
                rootObject
                disabled={disabled}
                onChange={(value) =>
                  updateConfig("payload", {
                    ...(isRecord(value) ? value : {}),
                    ...(targetField
                      ? { [targetField]: payload[targetField] }
                      : {}),
                    ...(action === "update_contact"
                      ? { lead_status: payload.lead_status }
                      : {}),
                  })
                }
              />
            </>
          )}
          {selected.type === "DELAY" && (
            <>
              <NativeField
                label="Wait time in seconds"
                value={
                  typeof selected.config.seconds === "number" &&
                  Number.isFinite(selected.config.seconds)
                    ? String(selected.config.seconds)
                    : ""
                }
                keyboardType="number-pad"
                disabled={disabled}
                onChange={(value) =>
                  updateConfig(
                    "seconds",
                    value.trim() ? Number(value) : Number.NaN,
                  )
                }
              />
              <NativeMessage message="Choose between one second and 30 days." />
            </>
          )}
          {selected.type === "APPROVAL" && (
            <NativeChoice
              label="Approval workflow"
              value={
                typeof selected.config.workflow_id === "string"
                  ? selected.config.workflow_id
                  : ""
              }
              disabled={disabled}
              options={[
                { value: "", label: "Use the default workflow" },
                ...approvals.map((workflow) => ({
                  value: workflow.id,
                  label: workflow.name,
                })),
              ]}
              onChange={(workflowId) => {
                const config = { ...selected.config };
                delete config.workflow_id;
                if (workflowId) config.workflow_id = workflowId;
                patch({ config });
              }}
            />
          )}
          {selected.type === "CONDITION" && (
            <>
              <NativeChoice
                label="Match rules"
                value={selected.config.mode === "any" ? "any" : "all"}
                disabled={disabled}
                options={[
                  { value: "all", label: "All rules" },
                  { value: "any", label: "Any rule" },
                ]}
                onChange={(mode) => updateConfig("mode", mode)}
              />
              {rules.map((rule, index) => (
                <View key={index} style={{ gap: tokens.space.md }}>
                  <NativeChoice
                    label={`Rule ${index + 1} fact`}
                    value={typeof rule.field === "string" ? rule.field : ""}
                    disabled={disabled}
                    options={factNames.map((field) => ({
                      value: field,
                      label: field.replaceAll("_", " "),
                    }))}
                    onChange={(field) =>
                      updateConfig(
                        "rules",
                        rules.map((item, itemIndex) =>
                          itemIndex === index ? { ...item, field } : item,
                        ),
                      )
                    }
                  />
                  <NativeChoice
                    label={`Rule ${index + 1} comparison`}
                    value={
                      typeof rule.operator === "string" ? rule.operator : "eq"
                    }
                    disabled={disabled}
                    options={operators.map((operator) => ({
                      value: operator,
                      label:
                        (
                          {
                            eq: "Equals",
                            ne: "Does not equal",
                            in: "Is in a list",
                            gt: "Greater than",
                            gte: "At least",
                            lt: "Less than",
                            lte: "At most",
                            exists: "Has a value",
                          } as Record<string, string>
                        )[operator] ?? operator,
                    }))}
                    onChange={(operator) =>
                      updateConfig(
                        "rules",
                        rules.map((item, itemIndex) =>
                          itemIndex === index
                            ? {
                                ...item,
                                operator,
                                value:
                                  operator === "in"
                                    ? []
                                    : ["gt", "gte", "lt", "lte"].includes(
                                          operator,
                                        )
                                      ? 0
                                      : "",
                              }
                            : item,
                        ),
                      )
                    }
                  />
                  {rule.operator !== "exists" && (
                    <NativeLiteralEditor
                      label={`Rule ${index + 1} comparison`}
                      value={rule.value ?? ""}
                      disabled={disabled}
                      onChange={(value) =>
                        updateConfig(
                          "rules",
                          rules.map((item, itemIndex) =>
                            itemIndex === index ? { ...item, value } : item,
                          ),
                        )
                      }
                    />
                  )}
                  {!disabled && (
                    <NativeButton
                      label={`Remove rule ${index + 1}`}
                      onPress={() =>
                        updateConfig(
                          "rules",
                          rules.filter((_, itemIndex) => index !== itemIndex),
                        )
                      }
                    />
                  )}
                </View>
              ))}
              {!disabled && (
                <NativeButton
                  label="Add rule"
                  onPress={() =>
                    updateConfig("rules", [
                      ...rules,
                      { field: "status", operator: "eq", value: "" },
                    ])
                  }
                />
              )}
              {destination("on_true", "On match")}
              {destination("on_false", "Otherwise")}
            </>
          )}
          {!["COMPLETE", "FAIL", "CONDITION"].includes(selected.type) && (
            <>
              {destination("next", "Next step")}
              {destination("on_failure", "On failure")}
            </>
          )}
          {["COMPLETE", "FAIL"].includes(selected.type) && (
            <NativeMessage
              message={
                selected.type === "COMPLETE"
                  ? "This path ends successfully."
                  : "This path stops with a recorded failure."
              }
            />
          )}
          {!disabled && (
            <NativeButton
              label="Remove step"
              onPress={() => {
                onChange(removeNode(graph, selected.id));
                setSelectedId("");
              }}
            />
          )}
        </View>
      )}
    </View>
  );
}
