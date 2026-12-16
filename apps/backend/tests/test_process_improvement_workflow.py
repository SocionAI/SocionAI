"""Tests for Process Improvement with Employee Feedback using AI & Baserow (n8n-8677)."""

from __future__ import annotations

import uuid

import pytest

from app.core.ssrf import SSRFBlockedException
from app.modules.automation.actions import validate_action
from app.modules.automation.process_improvement import (
    BaserowClient,
    build_process_improvement_graph,
)
from app.modules.automation.schemas import ACTION_PERMISSIONS, ProcessImprovementPresetRequest


def test_process_improvement_graph_builds_valid_7_node_dag() -> None:
    dto = ProcessImprovementPresetRequest(
        business_id=uuid.uuid4(),
        name="Weekly SOP Improvement",
        cadence="weekly",
        timezone="UTC",
        hour=9,
        minute=0,
        days_of_week=[0],
        include_baserow=True,
    )
    graph = build_process_improvement_graph(dto)
    assert graph.trigger == "schedule"
    node_ids = [n.id for n in graph.nodes]
    assert node_ids == ["trigger", "fetch", "analyze", "review", "apply", "notify", "done"]
    assert graph.nodes[3].type == "APPROVAL"
    for node in graph.nodes:
        if node.type == "ACTION":
            validate_action(node.config["action"], node.config["payload"])


def test_process_improvement_actions_registered_in_permissions() -> None:
    assert ACTION_PERMISSIONS["fetch_unprocessed_feedback"] == "automation:execute"
    assert ACTION_PERMISSIONS["analyze_process_feedback"] == "automation:execute"
    assert ACTION_PERMISSIONS["apply_sop_improvements"] == "automation:manage"


def test_process_improvement_manual_cadence_uses_manual_trigger() -> None:
    dto = ProcessImprovementPresetRequest(
        business_id=uuid.uuid4(),
        cadence="once",
        include_baserow=False,
    )
    graph = build_process_improvement_graph(dto)
    assert graph.trigger == "manual"


def test_baserow_client_blocks_ssrf_internal_targets() -> None:
    with pytest.raises(SSRFBlockedException):
        BaserowClient("https://169.254.169.254", "token-12345678")
    with pytest.raises(SSRFBlockedException):
        BaserowClient("https://localhost:8080", "token-12345678")
