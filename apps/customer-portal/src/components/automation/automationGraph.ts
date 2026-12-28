import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationNodeDTO,
  AutomationNodeType,
} from "@socion/ts-types";

export const automationNodeTypes: AutomationNodeType[] = [
  "TRIGGER",
  "CONDITION",
  "ACTION",
  "DELAY",
  "APPROVAL",
  "COMPLETE",
  "FAIL",
];
export const conditionOperators = [
  "eq",
  "ne",
  "in",
  "gt",
  "gte",
  "lt",
  "lte",
  "exists",
] as const;
export const automationLeadStatuses = [
  "NONE",
  "POTENTIAL_LEAD",
  "QUALIFIED_LEAD",
  "CONVERTED",
  "NOT_A_LEAD",
];
export const automationFactNames = [
  "business_id",
  "location_id",
  "campaign_id",
  "contact_id",
  "conversation_id",
  "approval_instance_id",
  "content_schedule_id",
  "record_id",
  "status",
  "previous_status",
  "platform",
  "rating",
  "lead_status",
  "lead_score",
  "is_vip",
  "message_type",
  "occurred_at",
];
export function actionPayload(action: string): Record<string, unknown> {
  if (action === "notification") return { title: "", message: "" };
  if (action === "create_campaign") return { name: "" };
  if (action === "create_task") return { campaign_id: "", title: "" };
  if (action === "update_contact")
    return { contact_id: "", lead_status: "NONE" };
  if (action === "generate_copy") return { topic: "" };
  if (action === "schedule_content")
    return { title: "", targets: [], scheduled_at: "" };
  return {};
}
export function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function validLiteral(value: unknown, depth = 0): boolean {
  if (depth > 8) return false;
  if (value === null || typeof value === "string" || typeof value === "boolean")
    return true;
  if (typeof value === "number") return Number.isFinite(value);
  if (Array.isArray(value))
    return value.every((item: unknown) => validLiteral(item, depth + 1));
  return (
    isRecord(value) &&
    Object.values(value).every((item) => validLiteral(item, depth + 1))
  );
}
export function nodeConfig(
  type: AutomationNodeType,
  capabilities: AutomationCapabilitiesDTO,
): Record<string, unknown> {
  if (type === "CONDITION")
    return { mode: "all", rules: [{ field: "", operator: "eq", value: "" }] };
  if (type === "ACTION") {
    const action =
      capabilities.actions.find((item) => item.available)?.key ?? "";
    return { action, payload: actionPayload(action) };
  }
  if (type === "DELAY") return { seconds: 60 };
  return {};
}
export function initialAutomationGraph(
  capabilities: AutomationCapabilitiesDTO,
): AutomationGraphDTO {
  return {
    trigger:
      capabilities.triggers.find((trigger) => trigger.available)?.key ?? "",
    nodes: [
      {
        id: "start",
        type: "TRIGGER",
        label: "Start",
        config: {},
        next: "complete",
      },
      { id: "complete", type: "COMPLETE", label: "Complete", config: {} },
    ],
  };
}
export function outgoingEdges(node: AutomationNodeDTO): string[] {
  return [node.next, node.on_true, node.on_false, node.on_failure].filter(
    (value): value is string => Boolean(value),
  );
}
export function automationGraphIssues(
  graph: AutomationGraphDTO,
  capabilities: AutomationCapabilitiesDTO,
): string[] {
  const issues: string[] = [];
  if (graph.nodes.length < 2) issues.push("Keep a start step and an end step.");
  if (
    !capabilities.triggers.some(
      (trigger) => trigger.key === graph.trigger && trigger.available,
    )
  )
    issues.push("Choose an available trigger.");
  if (graph.nodes.length > capabilities.limits.max_nodes)
    issues.push(`Use at most ${capabilities.limits.max_nodes} steps.`);
  const starts = graph.nodes.filter((node) => node.type === "TRIGGER");
  if (starts.length !== 1) issues.push("Keep exactly one start step.");
  if (!graph.nodes.some((node) => ["COMPLETE", "FAIL"].includes(node.type)))
    issues.push("Add a complete or fail step.");
  const nodes = new Map(graph.nodes.map((node) => [node.id, node]));
  if (nodes.size !== graph.nodes.length)
    issues.push("Every step needs a unique identifier.");
  for (const node of graph.nodes) {
    if (!node.label.trim() || node.label.length > 120)
      issues.push("Give every step a label of at most 120 characters.");
    if (!validLiteral(node.config))
      issues.push("Use finite numbers and simple literal values in step data.");
    if (outgoingEdges(node).some((target) => !nodes.has(target)))
      issues.push(
        `Reconnect the missing destination for ${node.label || "a step"}.`,
      );
    if (
      ["TRIGGER", "ACTION", "DELAY", "APPROVAL"].includes(node.type) &&
      !node.next
    )
      issues.push(`Choose the next step for ${node.label || "a step"}.`);
    if (node.type === "CONDITION") {
      if (node.next || node.on_failure)
        issues.push(
          "Conditions connect through the matching and otherwise branches only.",
        );
      if (!node.on_true || !node.on_false)
        issues.push("Connect both condition branches.");
      const rules = node.config.rules;
      if (
        !Array.isArray(rules) ||
        !rules.length ||
        rules.some(
          (rule: unknown) =>
            !isRecord(rule) ||
            typeof rule.field !== "string" ||
            !automationFactNames.includes(rule.field) ||
            !conditionOperators.includes(
              rule.operator as (typeof conditionOperators)[number],
            ) ||
            (["gt", "gte", "lt", "lte"].includes(String(rule.operator)) &&
              (typeof rule.value !== "number" ||
                !Number.isFinite(rule.value))) ||
            (rule.operator === "in" && !Array.isArray(rule.value)),
        )
      )
        issues.push(
          "Complete each condition rule using a supported fact and comparison value.",
        );
    }
    if (node.type === "TRIGGER") {
      if (
        graph.trigger === "schedule" &&
        (typeof node.config.scheduled_at !== "string" ||
          !Number.isFinite(Date.parse(node.config.scheduled_at)))
      )
        issues.push("Choose a scheduled start time.");
      if (graph.trigger !== "schedule" && Object.keys(node.config).length)
        issues.push("Only a scheduled trigger may include a start time.");
    }
    if (
      node.type === "DELAY" &&
      (!Number.isInteger(node.config.seconds) ||
        Number(node.config.seconds) < 1 ||
        Number(node.config.seconds) > 2592000)
    )
      issues.push("Set each delay between one second and 30 days.");
    if (
      node.type === "ACTION" &&
      !capabilities.actions.some(
        (action) => action.key === node.config.action && action.available,
      )
    )
      issues.push("Choose an available action for every action step.");
    if (node.type === "ACTION") {
      if (!isRecord(node.config.payload))
        issues.push("Action data must be a field group.");
      else {
        const payload = node.config.payload;
        if (payload.publish_now === true || payload.async_mode === true)
          issues.push(
            "Automation actions cannot bypass publishing review or launch untracked generation.",
          );
        if (
          node.config.action === "notification" &&
          (typeof payload.title !== "string" ||
            payload.title.trim().length < 2 ||
            typeof payload.message !== "string" ||
            payload.message.trim().length < 2)
        )
          issues.push(
            "Enter a notification title and message of at least two characters.",
          );
        if (
          node.config.action === "update_contact" &&
          !automationLeadStatuses.includes(String(payload.lead_status))
        )
          issues.push("Choose a supported contact lead status.");
      }
    }
    if (["COMPLETE", "FAIL"].includes(node.type) && outgoingEdges(node).length)
      issues.push("End steps cannot have outgoing connections.");
  }
  const active = new Set<string>();
  const visited = new Set<string>();
  const visit = (id: string): boolean => {
    if (active.has(id)) return false;
    if (visited.has(id)) return true;
    active.add(id);
    const node = nodes.get(id);
    if (node && outgoingEdges(node).some((target) => !visit(target)))
      return false;
    active.delete(id);
    visited.add(id);
    return true;
  };
  if (graph.nodes.some((node) => !visit(node.id)))
    issues.push("Remove circular connections before saving.");
  if (starts[0]) {
    const reachable = new Set<string>();
    const follow = (id: string): void => {
      if (reachable.has(id)) return;
      reachable.add(id);
      const node = nodes.get(id);
      if (node) outgoingEdges(node).forEach(follow);
    };
    follow(starts[0].id);
    if (graph.nodes.some((node) => !reachable.has(node.id)))
      issues.push("Connect every step to a path from the start step.");
  }
  return [...new Set(issues)];
}

export function automationErrorMessage(
  error: unknown,
  fallback: string,
  conflictMessage = "This workflow changed in another session. Reload it before saving your changes.",
): string {
  const code =
    isRecord(error) && isRecord(error.error)
      ? error.error.code
      : isRecord(error)
        ? error.code
        : null;
  if (
    code === "REVISION_CONFLICT" ||
    code === "CONFLICT" ||
    code === "CONFLICT_ERROR" ||
    (isRecord(error) && error.status === 409)
  )
    return conflictMessage;
  if (
    code === "PERMISSION_DENIED" ||
    code === "FORBIDDEN" ||
    (isRecord(error) && error.status === 403)
  )
    return "You do not have permission for this action. Contact your workspace administrator.";
  return fallback;
}
