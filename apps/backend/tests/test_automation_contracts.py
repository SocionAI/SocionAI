"""Adversarial workflow, condition and event contract validation."""

from copy import deepcopy
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.common.events import event_lineage, stage_business_event, validate_facts
from app.modules.automation.actions import validate_action
from app.modules.automation.schemas import Graph, evaluate_condition


def workflow_graph() -> dict:
    return {
        "trigger": "manual",
        "nodes": [
            {"id": "start", "type": "TRIGGER", "next": "condition"},
            {
                "id": "condition",
                "type": "CONDITION",
                "config": {
                    "mode": "all",
                    "rules": [{"field": "rating", "operator": "lt", "value": 3}],
                },
                "on_true": "notify",
                "on_false": "done",
            },
            {
                "id": "notify",
                "type": "ACTION",
                "config": {
                    "action": "notification",
                    "payload": {
                        "title": "Review follow-up",
                        "message": "A low rating needs attention.",
                    },
                },
                "next": "done",
            },
            {"id": "done", "type": "COMPLETE"},
        ],
    }


def test_valid_graph_accepts_shared_terminal_branches() -> None:
    assert len(Graph.model_validate(workflow_graph()).nodes) == 4


@pytest.mark.parametrize(
    "defect",
    [
        "cycle",
        "missing",
        "duplicate",
        "orphan",
        "two_triggers",
        "bad_trigger",
        "no_branch",
        "terminal_edge",
        "unknown_action",
        "bad_action",
        "bad_field",
        "bad_operator",
        "extra_root",
        "oversize",
        "arbitrary_expression",
    ],
)
def test_invalid_graph_is_rejected(defect: str) -> None:
    graph = deepcopy(workflow_graph())
    nodes = graph["nodes"]
    if defect == "cycle":
        nodes[2]["next"] = "start"
    elif defect == "missing":
        nodes[2]["next"] = "missing"
    elif defect == "duplicate":
        nodes[2]["id"] = "condition"
    elif defect == "orphan":
        nodes.append({"id": "orphan", "type": "COMPLETE"})
    elif defect == "two_triggers":
        nodes[2]["type"] = "TRIGGER"
    elif defect == "bad_trigger":
        graph["trigger"] = "birthday.without_consent"
    elif defect == "no_branch":
        del nodes[1]["on_false"]
    elif defect == "terminal_edge":
        nodes[3]["next"] = "start"
    elif defect == "unknown_action":
        nodes[2]["config"]["action"] = "exec"
    elif defect == "bad_action":
        nodes[2]["config"]["payload"]["url"] = "http://127.0.0.1"
    elif defect == "bad_field":
        nodes[1]["config"]["rules"][0]["field"] = "jwt_secret"
    elif defect == "bad_operator":
        nodes[1]["config"]["rules"][0]["operator"] = "eval"
    elif defect == "extra_root":
        graph["code"] = "print('unsafe')"
    elif defect == "oversize":
        nodes[2]["config"]["payload"]["message"] = "x" * 50000
    elif defect == "arbitrary_expression":
        nodes[1]["config"] = {"expression": "__import__('os')"}
    with pytest.raises((ValidationError, ValueError)):
        Graph.model_validate(graph)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(1, True), (2, True), (3, False), (None, False), ("1", False), (True, False), ({}, False)],
)
def test_numeric_conditions_fail_closed(value: object, expected: bool) -> None:
    assert (
        evaluate_condition(
            {"rules": [{"field": "rating", "operator": "lt", "value": 3}]}, {"rating": value}
        )
        is expected
    )


@pytest.mark.parametrize(
    ("operator", "expected", "actual", "matched"),
    [
        ("eq", "NEW", "NEW", True),
        ("eq", True, 1, False),
        ("ne", "NEW", None, False),
        ("in", ["NEW", "WON"], "WON", True),
        ("in", [1], True, False),
        ("exists", None, False, True),
        ("exists", None, None, False),
    ],
)
def test_scalar_conditions(operator: str, expected: object, actual: object, matched: bool) -> None:
    assert (
        evaluate_condition(
            {"rules": [{"field": "status", "operator": operator, "value": expected}]},
            {"status": actual},
        )
        is matched
    )


def test_any_and_all_have_distinct_semantics() -> None:
    rules = [
        {"field": "rating", "operator": "lt", "value": 3},
        {"field": "platform", "operator": "eq", "value": "google"},
    ]
    assert evaluate_condition({"mode": "any", "rules": rules}, {"rating": 5, "platform": "google"})
    assert not evaluate_condition(
        {"mode": "all", "rules": rules}, {"rating": 5, "platform": "google"}
    )


@pytest.mark.parametrize("seconds", [0, -1, True, "10", 2592001])
def test_delay_bounds(seconds: object) -> None:
    graph = {
        "trigger": "manual",
        "nodes": [
            {"id": "start", "type": "TRIGGER", "next": "wait"},
            {"id": "wait", "type": "DELAY", "config": {"seconds": seconds}, "next": "done"},
            {"id": "done", "type": "COMPLETE"},
        ],
    }
    with pytest.raises(ValidationError):
        Graph.model_validate(graph)


@pytest.mark.parametrize("scheduled_at", ["", "2027-01-01T12:00:00", "tomorrow"])
def test_schedule_requires_explicit_valid_timezone(scheduled_at: str) -> None:
    with pytest.raises(ValidationError):
        Graph.model_validate(
            {
                "trigger": "schedule",
                "nodes": [
                    {
                        "id": "start",
                        "type": "TRIGGER",
                        "config": {"scheduled_at": scheduled_at},
                        "next": "done",
                    },
                    {"id": "done", "type": "COMPLETE"},
                ],
            }
        )


@pytest.mark.parametrize(
    "facts",
    [
        {"access_token": "secret"},
        {"status": {"nested": True}},
        {"status": "x" * 129},
        {"rating": float("nan")},
    ],
)
def test_event_facts_reject_secrets_nested_and_unbounded_values(facts: dict) -> None:
    with pytest.raises(ValueError):
        validate_facts(facts)


def test_event_lineage_preserves_root_and_limits_depth() -> None:
    from unittest.mock import Mock

    db = Mock()
    root, org, business = uuid4(), uuid4(), uuid4()
    token = event_lineage.set((root, 7))
    try:
        stage_business_event(
            db,
            organization_id=org,
            event_type="contact.updated",
            business_id=business,
            facts={"status": "NEW"},
        )
        event = db.add.call_args.args[0]
        assert event.root_event_id == root and event.depth == 8
        assert event.organization_id == event.tenant_id == org
        event_lineage.set((root, 8))
        with pytest.raises(ValueError):
            stage_business_event(
                db,
                organization_id=org,
                event_type="contact.updated",
                business_id=business,
                facts={},
            )
        assert db.add.call_count == 1
    finally:
        event_lineage.reset(token)


def test_immediate_publication_is_not_an_automation_action() -> None:
    with pytest.raises(ValueError):
        validate_action(
            "schedule_content",
            {
                "business_id": str(uuid4()),
                "title": "Immediate",
                "publish_now": True,
                "targets": [{"provider_key": "meta", "external_account_ref_id": "sandbox"}],
            },
        )


def test_typed_event_record_binding_is_bounded() -> None:
    from app.modules.automation.actions import resolve_action_payload

    contact_id = str(uuid4())
    payload = {"contact_id": "$event.contact_id", "lead_status": "QUALIFIED_LEAD"}
    validate_action("update_contact", payload)
    assert resolve_action_payload(payload, {"contact_id": contact_id})["contact_id"] == contact_id
    assert payload["contact_id"] == "$event.contact_id"
    with pytest.raises(ValueError):
        validate_action("update_contact", {**payload, "contact_id": "$event.business_id"})
    with pytest.raises(ValueError):
        validate_action("update_contact", {**payload, "lead_status": "INVENTED_STATUS"})


def test_agency_automation_requires_explicit_delegation() -> None:
    from types import SimpleNamespace

    from app.modules.automation.service import allowed

    ctx = SimpleNamespace(
        has_permission=lambda _: True,
        is_agency_delegate=True,
        delegated_permissions=["automation:view"],
    )
    assert allowed(ctx, "automation:view")
    assert not allowed(ctx, "automation:execute")
    assert not allowed(ctx, "notifications:manage")


def test_date_condition_normalizes_timezone_and_rejects_ambiguous_values() -> None:
    config = {
        "rules": [{"field": "occurred_at", "operator": "gte", "value": "2027-01-01T12:00:00+00:00"}]
    }
    assert evaluate_condition(config, {"occurred_at": "2027-01-01T17:30:00+05:30"})
    assert not evaluate_condition(config, {"occurred_at": "2027-01-01T11:59:59+00:00"})
    assert not evaluate_condition(config, {"occurred_at": "2027-01-01T12:00:00"})
    with pytest.raises(ValidationError):
        evaluate_condition(
            {
                "rules": [
                    {"field": "occurred_at", "operator": "gte", "value": "2027-01-01T12:00:00"}
                ]
            },
            {},
        )
