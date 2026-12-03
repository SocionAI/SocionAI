"""Bounded workflow contracts; no expression evaluation or arbitrary code."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.common.events import EVENT_FIELDS, EVENT_TYPES, validate_facts

NodeType = Literal["TRIGGER", "CONDITION", "ACTION", "DELAY", "APPROVAL", "COMPLETE", "FAIL"]
ACTION_PERMISSIONS = {
    "notification": "notifications:manage",
    "create_campaign": "campaigns:manage",
    "create_task": "campaigns:manage",
    "update_contact": "inbox:contacts_manage",
    "generate_copy": "ai:generate_copy",
    "schedule_content": "posts:schedule",
    "crm_assign_lead": "crm:leads_manage",
    "crm_update_lead_status": "crm:leads_manage",
    "crm_update_contact_field": "crm:contacts_manage",
    "crm_add_tag": "crm:contacts_manage",
    "crm_remove_tag": "crm:contacts_manage",
    "crm_create_task": "crm:activities_manage",
    "crm_create_reminder": "crm:activities_manage",
    "crm_add_to_campaign": "crm:segments_manage",
    "crm_update_lifecycle_stage": "crm:contacts_manage",
    "seo_assign_recommendation": "seo:recommendations_manage",
    "seo_trigger_audit": "seo:audits_run",
}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class ConditionRule(Contract):
    field: str
    operator: Literal["eq", "ne", "in", "gt", "gte", "lt", "lte", "exists"]
    value: str | int | float | bool | list[str | int | float | bool] | None = None

    @model_validator(mode="after")
    def check_rule(self) -> ConditionRule:
        if self.field not in EVENT_FIELDS:
            raise ValueError("Unsupported condition field.")
        if self.operator == "in" and (not isinstance(self.value, list) or len(self.value) > 30):
            raise ValueError("Membership conditions need at most thirty scalar values.")
        if self.field == "occurred_at" and self.operator in {"gt", "gte", "lt", "lte"}:
            when = datetime.fromisoformat(str(self.value))
            if when.tzinfo is None:
                raise ValueError("Date conditions require an explicit time zone.")
        elif self.operator in {"gt", "gte", "lt", "lte"} and (
            isinstance(self.value, bool) or not isinstance(self.value, (int, float))
        ):
            raise ValueError("Ordering conditions need a numeric value.")
        return self


class Condition(Contract):
    mode: Literal["all", "any"] = "all"
    rules: list[ConditionRule] = Field(min_length=1, max_length=20)


class Node(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")
    type: NodeType
    label: str = Field(default="", max_length=120)
    config: dict = Field(default_factory=dict)
    next: str | None = None
    on_true: str | None = None
    on_false: str | None = None
    on_failure: str | None = None


class Graph(Contract):
    trigger: str
    nodes: list[Node] = Field(min_length=2, max_length=40)

    @model_validator(mode="after")
    def validate_graph(self) -> Graph:
        if self.trigger not in EVENT_TYPES:
            raise ValueError("This trigger has no supported event source.")
        if len(json.dumps(self.model_dump(), allow_nan=False)) > 48000:
            raise ValueError("Workflow definition is too large.")
        lookup = {n.id: n for n in self.nodes}
        roots = [n for n in self.nodes if n.type == "TRIGGER"]
        if len(lookup) != len(self.nodes) or len(roots) != 1:
            raise ValueError("Workflow requires unique node identifiers and one trigger.")
        for node in self.nodes:
            edges = [node.next, node.on_true, node.on_false, node.on_failure]
            if any(target not in lookup for target in edges if target):
                raise ValueError("A connection references a missing node.")
            if node.type in {"COMPLETE", "FAIL"}:
                if any(edges) or node.config:
                    raise ValueError("Terminal nodes cannot contain connections or configuration.")
            elif node.type == "CONDITION":
                Condition.model_validate(node.config)
                if not node.on_true or not node.on_false or node.next or node.on_failure:
                    raise ValueError("Conditions require true and false branches only.")
            else:
                if not node.next or node.on_true or node.on_false:
                    raise ValueError("Nonterminal nodes require a next connection.")
            if node.type == "DELAY":
                seconds = node.config.get("seconds")
                if (
                    set(node.config) != {"seconds"}
                    or type(seconds) is not int
                    or not 1 <= seconds <= 2592000
                ):
                    raise ValueError("Delay must be between one second and thirty days.")
            if node.type == "TRIGGER":
                if set(node.config) - {"scheduled_at"}:
                    raise ValueError("Unsupported trigger configuration.")
                if self.trigger == "schedule":
                    due = datetime.fromisoformat(str(node.config.get("scheduled_at", "")))
                    if due.tzinfo is None:
                        raise ValueError("Schedules require an explicit time zone.")
                elif node.config:
                    raise ValueError("Only schedule triggers accept a scheduled time.")
            if node.type == "APPROVAL":
                if set(node.config) - {"workflow_id"}:
                    raise ValueError("Unsupported approval configuration.")
                if node.config.get("workflow_id"):
                    uuid.UUID(str(node.config["workflow_id"]))
            if node.type == "ACTION":
                if (
                    set(node.config) != {"action", "payload"}
                    or node.config.get("action") not in ACTION_PERMISSIONS
                ):
                    raise ValueError("Action is unavailable or configuration is invalid.")
                if not isinstance(node.config["payload"], dict):
                    raise ValueError("Action payload must be an object.")
                from app.modules.automation.actions import validate_action

                validate_action(str(node.config["action"]), node.config["payload"])
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node_id: str) -> None:
            if node_id in visiting:
                raise ValueError("Workflow contains a cycle.")
            if node_id in visited:
                return
            visiting.add(node_id)
            node = lookup[node_id]
            for edge in (node.next, node.on_true, node.on_false, node.on_failure):
                if edge:
                    visit(edge)
            visiting.remove(node_id)
            visited.add(node_id)

        visit(roots[0].id)
        if len(visited) != len(self.nodes):
            raise ValueError("Every node must be reachable from the trigger.")
        return self


class WorkflowCreate(Contract):
    business_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    graph: Graph


class WorkflowUpdate(Contract):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    graph: Graph
    expected_revision: int = Field(ge=1)


class Lifecycle(Contract):
    action: Literal["activate", "pause", "archive", "duplicate"]
    expected_revision: int = Field(ge=1)


class RunControl(Contract):
    action: Literal["pause", "resume", "cancel", "retry"]


class RunRequest(Contract):
    facts: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_facts(self) -> RunRequest:
        validate_facts(self.facts)
        return self


def evaluate_condition(config: dict, facts: dict) -> bool:
    """Missing or incompatible values fail closed, including ordering comparisons."""
    condition = Condition.model_validate(config)
    results = []
    for rule in condition.rules:
        value = facts.get(rule.field)
        expected = rule.value
        if rule.field == "occurred_at" and rule.operator in {"gt", "gte", "lt", "lte"}:
            try:
                actual_date, expected_date = (
                    datetime.fromisoformat(str(value)),
                    datetime.fromisoformat(str(expected)),
                )
                result = (
                    actual_date.tzinfo is not None
                    and {
                        "gt": actual_date > expected_date,
                        "gte": actual_date >= expected_date,
                        "lt": actual_date < expected_date,
                        "lte": actual_date <= expected_date,
                    }[rule.operator]
                )
            except ValueError, TypeError:
                result = False
        elif rule.operator == "exists":
            result = value is not None
        elif value is None:
            result = False
        elif rule.operator in {"eq", "ne", "in"}:
            equal = type(value) is type(expected) and value == expected
            result = (
                equal
                if rule.operator == "eq"
                else (
                    not equal
                    if rule.operator == "ne"
                    else any(type(value) is type(v) and value == v for v in expected or [])
                )
            )
        elif (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and isinstance(expected, (int, float))
        ):
            result = {
                "gt": value > expected,
                "gte": value >= expected,
                "lt": value < expected,
                "lte": value <= expected,
            }[rule.operator]
        else:
            result = False
        results.append(result)
    return all(results) if condition.mode == "all" else any(results)
