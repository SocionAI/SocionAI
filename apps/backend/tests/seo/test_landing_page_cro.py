"""Tests for Landing Page CRO Analyzer (n8n #3100 parity) & Automation Workflow Preset."""

from __future__ import annotations

import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.ssrf import SSRFBlockedException
from app.main import app
from app.modules.ai_engine.adapters import SandboxDeterministicAiAdapter
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.automation.actions import validate_action
from app.modules.automation.schemas import ACTION_PERMISSIONS, LandingPageCroPresetRequest
from app.modules.automation.service import build_landing_page_cro_graph
from app.modules.seo.analyzers import extract_landing_page_cro_signals
from app.modules.seo.crawler import fetch_single_landing_page


@pytest.mark.asyncio
async def test_fetch_single_landing_page_blocks_ssrf_and_redirects() -> None:
    with pytest.raises(SSRFBlockedException):
        await fetch_single_landing_page("http://127.0.0.1/secret")

    def _redirect_private(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    with pytest.raises(SSRFBlockedException):
        await fetch_single_landing_page(
            "https://93.184.216.34/landing",
            transport=httpx.MockTransport(_redirect_private),
        )


@pytest.mark.asyncio
async def test_fetch_single_landing_page_and_extract_cro_signals() -> None:
    html = """
    <html lang="en">
      <head>
        <title>Acme Growth Platform</title>
        <meta name="description" content="Convert more visitors into pipeline." />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </head>
      <body>
        <h1>Double Your Demo Bookings</h1>
        <h2>Built for modern marketing teams</h2>
        <p>Automate your funnel and capture qualified leads in minutes.</p>
        <button>Start Free Trial</button>
        <a href="/demo" class="btn btn-primary">Book a Demo</a>
        <form action="/signup">
          <input type="email" name="email" />
          <input type="submit" value="Get Started" />
        </form>
      </body>
    </html>
    """

    def _ok(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            text=html,
        )

    page = await fetch_single_landing_page(
        "https://93.184.216.34/landing",
        transport=httpx.MockTransport(_ok),
    )
    assert page.status_code == 200
    signals = extract_landing_page_cro_signals(page.html, page.final_url)
    assert signals["title"] == "Acme Growth Platform"
    assert signals["h1"] == ["Double Your Demo Bookings"]
    assert "Start Free Trial" in signals["cta_texts"]
    assert "Book a Demo" in signals["cta_texts"]
    assert "Get Started" in signals["cta_texts"]
    assert signals["form_count"] == 1
    assert signals["form_field_count"] == 1


@pytest.mark.asyncio
async def test_sandbox_adapter_returns_10_cro_tips() -> None:
    adapter = SandboxDeterministicAiAdapter()
    res = await adapter.generate_text(
        AiGenerationRequest(
            model_key="gpt-4o",
            system_instructions="CRO audit",
            user_prompt="Audit https://example.com",
            response_format="JSON",
            metadata={
                "operation_type": "LANDING_PAGE_CRO_AUDIT",
                "business_name": "Acme Corp",
                "url": "https://example.com/pricing",
            },
        ),
        api_key=None,
    )
    parsed = json.loads(res.text)
    assert 0 <= parsed["overall_score"] <= 100
    assert len(parsed["optimization_tips"]) == 10
    assert parsed["optimization_tips"][0]["rank"] == 1
    assert "roast_summary" in parsed


def test_landing_page_cro_automation_preset_graph_and_actions() -> None:
    assert "fetch_landing_page" in ACTION_PERMISSIONS
    assert "analyze_landing_page_cro" in ACTION_PERMISSIONS

    biz_id = uuid.uuid4()
    dto = LandingPageCroPresetRequest(
        business_id=biz_id,
        url="https://example.com/landing",
        cadence="weekly",
        days_of_week=[0, 3],
    )
    graph = build_landing_page_cro_graph(dto)
    node_ids = [n.id for n in graph.nodes]
    assert node_ids == ["trigger", "fetch", "analyze", "notify", "done"]

    for node in graph.nodes:
        if node.type == "ACTION":
            validate_action(node.config["action"], node.config["payload"])


@pytest.mark.asyncio
async def test_landing_page_cro_api_and_automation_preset_e2e() -> None:
    from tests.tenancy_helpers import (
        create_mock_db_session,
        create_mock_organization,
        create_mock_user,
        fastapi_dependency_overrides,
    )

    org = create_mock_organization()
    owner = create_mock_user(email="owner@example.com")
    db = create_mock_db_session()
    biz_id = uuid.uuid4()

    mock_cro_result = {
        "url": "https://example.com/pricing",
        "final_url": "https://example.com/pricing",
        "status_code": 200,
        "response_time_ms": 140,
        "provider_key": "openai",
        "model_key": "gpt-4o",
        "is_sandbox": True,
        "tokens_used": 420,
        "failover_trail": [],
        "overall_score": 74,
        "dimension_scores": {"value_proposition": 78, "cta_effectiveness": 68},
        "roast_summary": "Hero copy is clear, but CTA lacks urgency.",
        "strengths": ["Clear H1"],
        "critical_blockers": ["Generic CTA"],
        "optimization_tips": [
            {
                "rank": i,
                "category": "CTA",
                "impact": "HIGH",
                "title": f"Tip {i}",
                "current_issue": "Generic button",
                "recommended_fix": "Use outcome-driven CTA",
                "copy_rewrite": "Get My Free Audit",
            }
            for i in range(1, 11)
        ],
        "page_signals": {"title": "Pricing"},
        "saved_recommendation_ids": [],
    }
    mock_workflow = {
        "id": str(uuid.uuid4()),
        "organization_id": str(org.id),
        "business_id": str(biz_id),
        "name": "Landing Page CRO Analyzer (OpenAI)",
        "status": "ACTIVE",
        "revision": 2,
    }

    with (
        fastapi_dependency_overrides(app, user=owner, org=org, role="OWNER", mock_db=db),
        patch(
            "app.modules.seo.service_growth.analyze_landing_page_cro",
            AsyncMock(return_value=mock_cro_result),
        ),
        patch(
            "app.modules.automation.service.create_landing_page_cro_preset",
            AsyncMock(return_value=SimpleNamespace(**mock_workflow) if False else mock_workflow),
        ),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            cro_resp = await client.post(
                "/api/v1/seo/landing-page/analyze",
                json={
                    "business_id": str(biz_id),
                    "url": "https://example.com/pricing",
                    "provider_key": "openai",
                    "model_key": "gpt-4o",
                },
            )
            assert cro_resp.status_code == 200
            cro_data = cro_resp.json()["data"]
            assert cro_data["overall_score"] == 74
            assert len(cro_data["optimization_tips"]) == 10

            preset_resp = await client.post(
                "/api/v1/automations/presets/landing-page-cro",
                headers={"Idempotency-Key": str(uuid.uuid4())},
                json={
                    "business_id": str(biz_id),
                    "url": "https://example.com/pricing",
                    "cadence": "once",
                },
            )
            assert preset_resp.status_code == 201
            assert preset_resp.json()["data"]["status"] == "ACTIVE"
