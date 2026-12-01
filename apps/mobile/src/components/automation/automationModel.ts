import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationNodeDTO,
  AutomationNodeType,
} from "@damco/ts-types";
export const nodeTypes: AutomationNodeType[] = [
  "TRIGGER",
  "CONDITION",
  "ACTION",
  "DELAY",
  "APPROVAL",
  "COMPLETE",
  "FAIL",
];
export const terminalStatuses = new Set([
  "CANCELLED",
  "COMPLETED",
  "FAILED",
  "DEAD_LETTER",
  "BLOCKED",
]);
export const runStatuses = [
  "QUEUED",
  "RUNNING",
  "WAITING",
  "WAITING_APPROVAL",
  "RETRYING",
  "PAUSED",
  ...terminalStatuses,
];
export const factNames = [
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
export const operators = ["eq", "ne", "in", "gt", "gte", "lt", "lte", "exists"];
export function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
export function defaultGraph(
  capabilities: AutomationCapabilitiesDTO,
): AutomationGraphDTO {
  const action =
    capabilities.actions.find(
      (item) => item.key === "notification" && item.available,
    ) ?? capabilities.actions.find((item) => item.available);
  return {
    trigger:
      capabilities.triggers.find(
        (item) => item.key === "manual" && item.available,
      )?.key ??
      capabilities.triggers.find((item) => item.available)?.key ??
      "",
    nodes: [
      {
        id: "start",
        type: "TRIGGER",
        label: "Start",
        config: {},
        next: action ? "action" : "complete",
      },
      ...(action
        ? [
            {
              id: "action",
              type: "ACTION" as const,
              label: action.label,
              config: {
                action: action.key,
                payload: actionPayload(action.key),
              },
              next: "complete",
            },
          ]
        : []),
      { id: "complete", type: "COMPLETE", label: "Complete", config: {} },
    ],
  };
}
export function actionPayload(action: string): Record<string, unknown> {
  if (action === "notification") return { title: "", message: "" };
  if (action === "create_campaign") return { name: "" };
  if (action === "create_task")
    return { campaign_id: "$event.campaign_id", title: "" };
  if (action === "update_contact")
    return { contact_id: "$event.contact_id", lead_status: "NONE" };
  if (action === "generate_copy") return { topic: "" };
  if (action === "schedule_content")
    return { title: "", targets: [], scheduled_at: "" };
  return {};
}
export function configFor(
  type: AutomationNodeType,
  capabilities: AutomationCapabilitiesDTO,
): Record<string, unknown> {
  if (type === "ACTION") {
    const action =
      capabilities.actions.find((item) => item.available)?.key ?? "";
    return { action, payload: actionPayload(action) };
  }
  if (type === "DELAY") return { seconds: 60 };
  if (type === "CONDITION")
    return {
      mode: "all",
      rules: [{ field: "status", operator: "eq", value: "" }],
    };
  return {};
}
export function removeNode(
  graph: AutomationGraphDTO,
  id: string,
): AutomationGraphDTO {
  return {
    ...graph,
    nodes: graph.nodes
      .filter((node) => node.id !== id)
      .map((node) => {
        const next = { ...node };
        for (const edge of [
          "next",
          "on_true",
          "on_false",
          "on_failure",
        ] as const)
          if (next[edge] === id) delete next[edge];
        return next;
      }),
  };
}
export function safeAutomationError(error: unknown, fallback: string): string {
  if (
    isRecord(error) &&
    (error.statusCode === 409 || error.code === "CONFLICT_ERROR")
  )
    return "This workflow changed in another session. Reload the saved version before trying again.";
  if (isRecord(error) && error.statusCode === 403)
    return "You do not have permission for this action in the selected workspace.";
  return fallback;
}
export function draftIssues(
  name: string,
  businessId: string,
  graph: AutomationGraphDTO,
  capabilities: AutomationCapabilitiesDTO,
): string[] {
  const issues: string[] = [];
  if (name.trim().length < 2 || name.trim().length > 160)
    issues.push("Use a workflow name between 2 and 160 characters.");
  if (
    !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(
      businessId,
    )
  )
    issues.push("Choose a business for this workflow.");
  if (
    !capabilities.triggers.some(
      (item) => item.key === graph.trigger && item.available,
    )
  )
    issues.push("Choose an available trigger.");
  if (graph.nodes.length > capabilities.limits.max_nodes)
    issues.push("This workflow has too many steps.");
  const lookup = new Map(graph.nodes.map((node) => [node.id, node]));
  if (
    lookup.size !== graph.nodes.length ||
    graph.nodes.filter((node) => node.type === "TRIGGER").length !== 1
  )
    issues.push("Keep one start step and unique step identifiers.");
  const edges = (node: AutomationNodeDTO): string[] =>
    [node.next, node.on_true, node.on_false, node.on_failure].filter(
      (edge): edge is string => Boolean(edge),
    );
  for (const node of graph.nodes) {
    if (!node.label.trim()) issues.push("Give every step a label.");
    if (edges(node).some((edge) => !lookup.has(edge)))
      issues.push("Reconnect missing step destinations.");
    if (
      node.type === "CONDITION"
        ? !node.on_true || !node.on_false || node.next || node.on_failure
        : !["COMPLETE", "FAIL"].includes(node.type) && !node.next
    )
      issues.push("Connect each step, including both condition branches.");
    if (["COMPLETE", "FAIL"].includes(node.type) && edges(node).length)
      issues.push("End steps cannot have connections.");
    if (
      node.type === "DELAY" &&
      (!Number.isInteger(node.config.seconds) ||
        Number(node.config.seconds) < 1 ||
        Number(node.config.seconds) > 2592000)
    )
      issues.push("Wait times must be between one second and 30 days.");
    if (
      node.type === "TRIGGER" &&
      graph.trigger === "schedule" &&
      (typeof node.config.scheduled_at !== "string" ||
        !/(Z|[+-]\d{2}:\d{2})$/.test(node.config.scheduled_at) ||
        !Number.isFinite(Date.parse(node.config.scheduled_at)))
    )
      issues.push("Enter a scheduled start with its time zone.");
    if (
      node.type === "ACTION" &&
      !capabilities.actions.some(
        (action) => action.key === node.config.action && action.available,
      )
    )
      issues.push("Choose an available action for every action step.");
    if (node.type === "CONDITION") {
      const rules = node.config.rules;
      const scalar = (value: unknown): boolean =>
        value === null ||
        typeof value === "string" ||
        typeof value === "boolean" ||
        (typeof value === "number" && Number.isFinite(value));
      if (
        !["all", "any"].includes(String(node.config.mode)) ||
        !Array.isArray(rules) ||
        rules.length < 1 ||
        rules.length > 20 ||
        rules.some(
          (rule: unknown) =>
            !isRecord(rule) ||
            !factNames.includes(String(rule.field)) ||
            !operators.includes(String(rule.operator)) ||
            (rule.operator !== "exists" &&
              !(
                scalar(rule.value) ||
                (Array.isArray(rule.value) &&
                  rule.value.length <= 30 &&
                  rule.value.every(scalar))
              )) ||
            (rule.operator === "in" && !Array.isArray(rule.value)) ||
            (["gt", "gte", "lt", "lte"].includes(String(rule.operator)) &&
              (typeof rule.value !== "number" || !Number.isFinite(rule.value))),
        )
      )
        issues.push(
          "Complete condition rules using supported facts and comparison values.",
        );
    }
    if (node.type === "ACTION") {
      const payload = node.config.payload;
      const action = node.config.action;
      if (!isRecord(payload)) {
        issues.push("Provide an action field group.");
        continue;
      }
      if (
        payload.business_id !== undefined &&
        payload.business_id !== businessId
      )
        issues.push("The action business must match this workflow's business.");
      if (
        action === "notification" &&
        (typeof payload.title !== "string" ||
          payload.title.trim().length < 2 ||
          payload.title.length > 160 ||
          typeof payload.message !== "string" ||
          payload.message.trim().length < 2 ||
          payload.message.length > 2000)
      )
        issues.push("Complete the notification title and message.");
      if (
        action === "create_task" &&
        (typeof payload.title !== "string" ||
          payload.title.trim().length < 2 ||
          payload.title.length > 240 ||
          (payload.campaign_id !== "$event.campaign_id" &&
            !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(
              String(payload.campaign_id),
            )))
      )
        issues.push("Choose the task's campaign source and enter its title.");
      if (
        action === "update_contact" &&
        (![
          "NONE",
          "POTENTIAL_LEAD",
          "QUALIFIED_LEAD",
          "CONVERTED",
          "NOT_A_LEAD",
        ].includes(String(payload.lead_status)) ||
          (payload.contact_id !== "$event.contact_id" &&
            !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(
              String(payload.contact_id),
            )))
      )
        issues.push("Choose the contact source and a supported lead status.");
      if (
        action === "create_campaign" &&
        (typeof payload.name !== "string" || payload.name.trim().length < 2)
      )
        issues.push("Enter the campaign name in action data.");
      if (
        action === "generate_copy" &&
        (typeof payload.topic !== "string" || !payload.topic.trim())
      )
        issues.push("Enter the topic for AI copy generation.");
      if (
        action === "schedule_content" &&
        (!Array.isArray(payload.targets) ||
          !payload.targets.length ||
          typeof payload.scheduled_at !== "string" ||
          !Number.isFinite(Date.parse(payload.scheduled_at)) ||
          !/(Z|[+-]\d{2}:\d{2})$/.test(payload.scheduled_at))
      )
        issues.push(
          "Choose publishing targets and a scheduled date with its time zone.",
        );
    }
  }
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const visit = (id: string): boolean => {
    if (visiting.has(id)) return false;
    if (visited.has(id)) return true;
    visiting.add(id);
    const node = lookup.get(id);
    if (node && edges(node).some((edge) => !visit(edge))) return false;
    visiting.delete(id);
    visited.add(id);
    return true;
  };
  const start = graph.nodes.find((node) => node.type === "TRIGGER");
  if (start && !visit(start.id))
    issues.push("Remove circular step connections.");
  else if (visited.size !== graph.nodes.length)
    issues.push("Connect every step to the start path.");
  return [...new Set(issues)];
}
