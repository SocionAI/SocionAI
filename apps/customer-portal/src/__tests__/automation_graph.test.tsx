import { webcrypto } from "node:crypto";
import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationNodeDTO,
} from "@socion/ts-types";
import React, { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AutomationGraphEditor } from "../components/automation/AutomationGraphEditor";
import { AutomationLiteralEditor } from "../components/automation/AutomationLiteralEditor";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;
const capabilities: AutomationCapabilitiesDTO = {
  triggers: [
    { key: "manual", label: "Manual start", available: true },
    {
      key: "schedule",
      label: "Scheduled start",
      available: false,
      reason: "Scheduling is unavailable in this workspace.",
    },
  ],
  actions: [
    { key: "notification", label: "Notify workspace", available: true },
    { key: "update_contact", label: "Update contact", available: true },
    { key: "create_task", label: "Create task", available: true },
    {
      key: "send_message",
      label: "Send a message",
      available: false,
      reason: "Messaging requires an approved connection.",
    },
  ],
  permissions: { view: true, manage: true, execute: true },
  limits: { max_nodes: 40, max_attempts: 3 },
};
const initialGraph: AutomationGraphDTO = {
  trigger: "manual",
  nodes: [
    {
      id: "start",
      type: "TRIGGER",
      label: "Start",
      config: {},
      next: "finish",
    },
    { id: "finish", type: "COMPLETE", label: "Complete", config: {} },
  ],
};
const branchingGraph: AutomationGraphDTO = {
  trigger: "manual",
  nodes: [
    {
      id: "start",
      type: "TRIGGER",
      label: "Start",
      config: {},
      next: "condition",
    },
    {
      id: "condition",
      type: "CONDITION",
      label: "Decide",
      config: {
        mode: "all",
        rules: [{ field: "rating", operator: "eq", value: 3 }],
      },
      on_true: "action",
      on_false: "delay",
    },
    {
      id: "action",
      type: "ACTION",
      label: "Compose",
      config: {
        action: "notification",
        payload: {
          title: "Hello",
          message: "A workflow needs review",
        },
      },
      next: "approval",
      on_failure: "failure",
    },
    {
      id: "delay",
      type: "DELAY",
      label: "Wait",
      config: { seconds: 60 },
      next: "approval",
    },
    {
      id: "approval",
      type: "APPROVAL",
      label: "Review",
      config: {},
      next: "finish",
    },
    { id: "finish", type: "COMPLETE", label: "Complete", config: {} },
    { id: "failure", type: "FAIL", label: "Stop", config: {} },
  ],
};
let root: Root | null;
let container: HTMLDivElement;
let latestGraph: AutomationGraphDTO;

async function mountGraph(
  graph = initialGraph,
  disabled = false,
  limits = capabilities.limits,
  availableCapabilities = capabilities,
): Promise<void> {
  latestGraph = structuredClone(graph);
  function Harness() {
    const [draft, setDraft] = useState(latestGraph);
    return (
      <AutomationGraphEditor
        graph={draft}
        capabilities={{ ...availableCapabilities, limits }}
        disabled={disabled}
        approvalWorkflows={[
          {
            id: "55555555-5555-4555-8555-555555555555",
            name: "Editorial approval",
          },
        ]}
        onChange={(next) => {
          latestGraph = next;
          setDraft(next);
        }}
      />
    );
  }
  await act(async () => {
    root = createRoot(container);
    root.render(<Harness />);
  });
}

function node(id: string): AutomationNodeDTO {
  const found = latestGraph.nodes.find((item) => item.id === id);
  if (!found) throw new Error(`Missing workflow step: ${id}`);
  return found;
}

function button(name: string): HTMLButtonElement {
  const found = Array.from(container.querySelectorAll("button")).find(
    (item) =>
      (item.getAttribute("aria-label") ?? item.textContent)?.trim() === name,
  );
  if (!found) throw new Error(`Missing button: ${name}`);
  return found;
}

type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
function control(label: string): Control {
  const direct = Array.from(
    container.querySelectorAll<Control>("input, select, textarea"),
  ).find((item) => item.getAttribute("aria-label") === label);
  if (direct) return direct;
  const wrapper = Array.from(container.querySelectorAll("label")).find(
    (item) => item.textContent?.replaceAll("*", "").trim() === label,
  );
  const found = wrapper?.htmlFor
    ? document.getElementById(wrapper.htmlFor)
    : wrapper?.querySelector("input, select, textarea");
  if (!(
    found instanceof HTMLInputElement ||
    found instanceof HTMLSelectElement ||
    found instanceof HTMLTextAreaElement
  ))
    throw new Error(`Missing labeled control: ${label}`);
  return found;
}

async function change(label: string, value: string): Promise<void> {
  const element = control(label);
  const prototype =
    element instanceof HTMLSelectElement
      ? HTMLSelectElement.prototype
      : element instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : HTMLInputElement.prototype;
  await act(async () => {
    Object.getOwnPropertyDescriptor(prototype, "value")?.set?.call(
      element,
      value,
    );
    element.dispatchEvent(
      new Event(element instanceof HTMLSelectElement ? "change" : "input", {
        bubbles: true,
      }),
    );
  });
}

async function click(name: string): Promise<void> {
  await act(async () => {
    button(name).click();
  });
}

beforeEach(() => {
  vi.stubGlobal("crypto", webcrypto);
  root = null;
  container = document.createElement("div");
  document.body.appendChild(container);
});
afterEach(() => {
  act(() => root?.unmount());
  root = null;
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Automation visual graph editing", () => {
  it("uses only fixed contact and campaign event bindings and the supported lead statuses", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Compose");
    await change("Action", "update_contact");
    expect(
      Array.from((control("Lead status") as HTMLSelectElement).options).map(
        (option) => option.value,
      ),
    ).toEqual([
      "NONE",
      "POTENTIAL_LEAD",
      "QUALIFIED_LEAD",
      "CONVERTED",
      "NOT_A_LEAD",
    ]);
    expect(
      Array.from((control("Contact source") as HTMLSelectElement).options).map(
        (option) => option.value,
      ),
    ).toEqual(["specific", "event"]);
    await change("Contact identifier", "77777777-7777-4777-8777-777777777777");
    await change("Contact source", "event");
    await change("Lead status", "QUALIFIED_LEAD");
    expect(node("action").config.payload).toEqual({
      contact_id: "$event.contact_id",
      lead_status: "QUALIFIED_LEAD",
    });
    expect(
      Array.from(container.querySelectorAll("label")).some(
        (label) =>
          label.textContent?.replaceAll("*", "").trim() ===
          "Contact identifier",
      ),
    ).toBe(false);
    await change("Contact source", "specific");
    expect(control("Contact identifier").value).toBe("");
    await change("Action", "create_task");
    expect(
      Array.from((control("Campaign source") as HTMLSelectElement).options).map(
        (option) => option.value,
      ),
    ).toEqual(["specific", "event"]);
    await change("Campaign identifier", "88888888-8888-4888-8888-888888888888");
    await change("Campaign source", "event");
    await change("Action data: title value", "Follow up with this lead");
    expect(node("action").config.payload).toEqual({
      campaign_id: "$event.campaign_id",
      title: "Follow up with this lead",
    });
    expect(
      Array.from(container.querySelectorAll("label")).some(
        (label) =>
          label.textContent?.replaceAll("*", "").trim() ===
          "Campaign identifier",
      ),
    ).toBe(false);
    await change("Campaign source", "specific");
    expect(control("Campaign identifier").value).toBe("");
  });

  it("stores a zoned schedule only for the schedule trigger and clears it when returning to manual", async () => {
    const scheduleCapabilities = structuredClone(capabilities);
    scheduleCapabilities.triggers = scheduleCapabilities.triggers.map(
      (trigger) => ({ ...trigger, available: true }),
    );
    await mountGraph(
      initialGraph,
      false,
      capabilities.limits,
      scheduleCapabilities,
    );
    expect(container.querySelector('input[type="datetime-local"]')).toBeNull();
    await change("Trigger", "schedule");
    await change("Scheduled start", "2026-12-02T12:30");
    expect(node("start").config.scheduled_at).toBe(
      new Date("2026-12-02T12:30").toISOString(),
    );
    await change("Trigger", "manual");
    expect(container.querySelector('input[type="datetime-local"]')).toBeNull();
    expect(node("start").config).toEqual({});
  });

  it("preserves nested records, lists and boolean values in the standalone literal form", async () => {
    let latestValue: unknown = {
      title: "Hello",
      targets: ["facebook"],
      metadata: { requiresApproval: true },
    };
    function Harness() {
      const [value, setValue] = useState(latestValue);
      return (
        <AutomationLiteralEditor
          label="Literal data"
          value={value}
          onChange={(next) => {
            latestValue = next;
            setValue(next);
          }}
        />
      );
    }
    await act(async () => {
      root = createRoot(container);
      root.render(<Harness />);
    });
    await change("Literal data: title value", "Autumn offer");
    await change("Literal data: targets item 1 value", "linkedin");
    await change("Literal data: metadata: requiresApproval value", "false");
    expect(latestValue).toEqual({
      title: "Autumn offer",
      targets: ["linkedin"],
      metadata: { requiresApproval: false },
    });
  });

  it("adds every supported step type through labeled controls without requiring a code editor", async () => {
    await mountGraph();
    for (const type of ["CONDITION", "ACTION", "DELAY", "APPROVAL", "FAIL"]) {
      await change("Add step type", type);
      await click("Add step");
    }
    expect(new Set(latestGraph.nodes.map((item) => item.type))).toEqual(
      new Set([
        "TRIGGER",
        "CONDITION",
        "ACTION",
        "DELAY",
        "APPROVAL",
        "COMPLETE",
        "FAIL",
      ]),
    );
    expect(
      container.querySelectorAll('ol[aria-label="Workflow steps"] > li'),
    ).toHaveLength(7);
    expect(control("Step type")).toBeInstanceOf(HTMLSelectElement);
    expect(container.querySelector("textarea")).toBeNull();
  });

  it("edits condition branches and separate action failure paths with typed rules", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Decide");
    await change("On match", "finish");
    await change("Otherwise", "failure");
    await change("Match rules", "any");
    await change("Rule 1 fact name", "lead_score");
    await change("Rule 1 comparison", "gte");
    await change("Rule 1 comparison value type", "number");
    await change("Rule 1 comparison value", "4");
    expect(node("condition")).toMatchObject({
      on_true: "finish",
      on_false: "failure",
      config: {
        mode: "any",
        rules: [{ field: "lead_score", operator: "gte", value: 4 }],
      },
    });
    expect(container.textContent).toContain("On match → Complete");
    expect(container.textContent).toContain("Otherwise → Stop");
    expect(node("condition").on_failure).toBeUndefined();
    expect(
      Array.from(container.querySelectorAll("label")).some(
        (label) => label.textContent?.trim() === "On failure",
      ),
    ).toBe(false);
    await click("Edit Compose");
    await change("On failure", "finish");
    expect(node("action").on_failure).toBe("finish");
  });

  it("edits the supported notification title and message without accepting reserved field names", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Compose");
    await change("Action data: title value", "Autumn offer");
    await change("Action data: message value", "Review the autumn offer");
    expect(node("action").config.payload).toEqual({
      title: "Autumn offer",
      message: "Review the autumn offer",
    });
    await change("Action data new field name", "__proto__");
    await act(async () => {
      control("Action data new field name")
        .closest("div")
        ?.querySelector("button")
        ?.click();
    });
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "unique field name",
    );
    expect(
      Object.hasOwn(node("action").config.payload as object, "__proto__"),
    ).toBe(false);
  });

  it("edits delay and approval configuration using bounded and named inputs", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Wait");
    const delay = control("Wait time (seconds)") as HTMLInputElement;
    expect(delay.min).toBe("1");
    expect(delay.max).toBe("2592000");
    await change("Wait time (seconds)", "120");
    expect(node("delay").config.seconds).toBe(120);
    await click("Edit Review");
    await change("Approval workflow", "55555555-5555-4555-8555-555555555555");
    expect(node("approval").config.workflow_id).toBe(
      "55555555-5555-4555-8555-555555555555",
    );
  });

  it("removes outgoing connections when an action becomes an end step", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Compose");
    await change("Step type", "COMPLETE");
    expect(node("action").next).toBeUndefined();
    expect(node("action").on_failure).toBeUndefined();
    expect(container.textContent).toContain("This path ends successfully.");
  });

  it("clears every incoming edge when a referenced step is removed", async () => {
    await mountGraph(branchingGraph);
    await click("Edit Wait");
    await click("Remove step");
    expect(latestGraph.nodes.some((item) => item.id === "delay")).toBe(false);
    expect(
      latestGraph.nodes.some((item) =>
        [item.next, item.on_true, item.on_false, item.on_failure].includes(
          "delay",
        ),
      ),
    ).toBe(false);
    expect(container.textContent).not.toContain("Missing step");
  });

  it("shows unavailable capability reasons and prevents selecting their options", async () => {
    await mountGraph(branchingGraph);
    const trigger = control("Trigger") as HTMLSelectElement;
    expect(
      Array.from(trigger.options).find((option) => option.value === "schedule")
        ?.disabled,
    ).toBe(true);
    expect(container.textContent).toContain(
      "Scheduling is unavailable in this workspace.",
    );
    await click("Edit Compose");
    const action = control("Action") as HTMLSelectElement;
    expect(
      Array.from(action.options).find(
        (option) => option.value === "send_message",
      )?.disabled,
    ).toBe(true);
    expect(container.textContent).toContain(
      "Messaging requires an approved connection.",
    );
  });

  it("keeps inspection available while disabling edits for a read-only workflow", async () => {
    await mountGraph(branchingGraph, true);
    await click("Edit Decide");
    expect(control("Step label").matches(":disabled")).toBe(true);
    expect(control("On match").matches(":disabled")).toBe(true);
    expect(control("Trigger").matches(":disabled")).toBe(true);
    expect(
      Array.from(container.querySelectorAll("button")).some(
        (item) => item.textContent?.trim() === "Add step",
      ),
    ).toBe(false);
    expect(
      Array.from(container.querySelectorAll("button")).some(
        (item) => item.textContent?.trim() === "Remove step",
      ),
    ).toBe(false);
  });

  it("honors the server-advertised maximum number of steps", async () => {
    await mountGraph(initialGraph, false, { max_nodes: 2, max_attempts: 3 });
    expect(button("Add step").disabled).toBe(true);
    await click("Add step");
    expect(latestGraph.nodes).toHaveLength(2);
  });
});
