"""
Test Suite: Phase 8A Ecosystem, Low-Code, Voice AI, Search & Deeper Sub-Models (/api/v1/ecosystem/*).
"""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.ecosystem.models import VisualWorkflowDefinition
from tests.tenancy_helpers import (
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_developer_app_and_visual_workflow(client: TestClient) -> None:
    user = create_mock_user(email="dev@example.com")
    org = create_mock_organization(name="Ecosystem Org")

    with fastapi_dependency_overrides(app, user, org) as (mock_db, _ctx):
        app_res = client.post(
            "/api/v1/ecosystem/developer/apps",
            json={"name": "SocionAI Webhook App", "redirect_uris": ["https://app.example.com/cb"]},
        )
        assert app_res.status_code == 201
        app_data = app_res.json()["data"]
        assert app_data["client_id"].startswith("socionai_app_")
        assert app_data["client_secret"].startswith("socionai_sec_")

        wf_res = client.post(
            "/api/v1/ecosystem/workflows",
            json={
                "name": "Lead Enrichment Flow",
                "trigger_type": "WEBHOOK",
                "nodes_json": [{"id": "n1", "type": "trigger"}],
                "edges_json": [],
            },
        )
        assert wf_res.status_code == 201
        wf_id = uuid.UUID(wf_res.json()["data"]["id"])

        mock_db.get.return_value = VisualWorkflowDefinition(
            id=wf_id,
            organization_id=org.id,
            tenant_id=org.id,
            name="Lead Enrichment Flow",
            trigger_type="WEBHOOK",
            nodes_json=[{"id": "n1", "type": "trigger"}],
            edges_json=[],
            is_active=True,
        )
        exec_res = client.post(
            f"/api/v1/ecosystem/workflows/{wf_id}/execute",
            json={"input_json": {"lead_id": "123"}},
        )
        assert exec_res.status_code == 200
        assert exec_res.json()["data"]["output_json"]["nodes_executed"] == 1


def test_voice_ai_consent_gate_and_submodels(client: TestClient) -> None:
    user = create_mock_user(email="ops@example.com")
    org = create_mock_organization(name="Ops Org")

    with fastapi_dependency_overrides(app, user, org):
        blocked = client.post(
            "/api/v1/ecosystem/voice-ai/interactions",
            json={
                "caller_number_masked": "+1-555-***-0199",
                "recording_consent_granted": False,
                "transcript": "Unauthorized transcript",
            },
        )
        assert blocked.status_code in (400, 422)

        missing_reference = client.post(
            "/api/v1/ecosystem/voice-ai/interactions",
            json={
                "caller_number_masked": "+1-555-***-0199",
                "recording_consent_granted": True,
                "transcript": "Customer requested callback at 2pm.",
                "sentiment": "POSITIVE",
            },
        )
        assert missing_reference.status_code == 422

        allowed = client.post(
            "/api/v1/ecosystem/voice-ai/interactions",
            json={
                "caller_number_masked": "+1-555-***-0199",
                "recording_consent_granted": True,
                "consent_reference": "CALL-2026-0042 consent captured at call start",
                "transcript": "Customer requested callback at 2pm.",
                "sentiment": "POSITIVE",
            },
        )
        assert allowed.status_code == 201
        assert allowed.json()["data"]["recording_consent_granted"] is True
        evidence = allowed.json()["data"].get("consent_evidence_json") or {}
        assert evidence.get("reference"), "consent reference must be persisted as evidence"
        assert evidence.get("verification_status") == "USER_DECLARED"

        doc_res = client.post(
            "/api/v1/ecosystem/search/documents",
            json={
                "entity_type": "KNOWLEDGE_BASE",
                "entity_id": "kb-001",
                "title": "OAuth Setup Guide",
                "snippet": "Configure Google and Meta OAuth safely.",
                "tags_json": ["oauth", "security"],
            },
        )
        assert doc_res.status_code == 201

        quote_res = client.post(
            "/api/v1/ecosystem/crm/quotations",
            json={
                "quote_number": "Q-2026-001",
                "customer_email": "buyer@example.com",
                "total_cents": 25000,
                "currency": "USD",
            },
        )
        assert quote_res.status_code == 201

        widget_res = client.post(
            "/api/v1/ecosystem/bookings/widgets",
            json={"widget_name": "Demo Scheduler", "slug": "demo-scheduler"},
        )
        assert widget_res.status_code == 201

        cb_res = client.post(
            "/api/v1/ecosystem/callbacks",
            json={
                "customer_phone_masked": "+1-555-***-0144",
                "scheduled_for": datetime(2026, 12, 26, 14, 0, tzinfo=timezone.utc).isoformat(),
            },
        )
        assert cb_res.status_code == 201

        tax_res = client.post(
            "/api/v1/ecosystem/billing/tax-rates",
            json={"region_code": "US-CA", "label": "California Sales Tax", "rate_bps": 725},
        )
        assert tax_res.status_code == 201
