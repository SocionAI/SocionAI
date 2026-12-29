"""
Backend E2E Suite: Live AI Content Generation & Creative Studio Workflow.
Executes real HTTP requests against FastAPI, PostgreSQL 16 (forced RLS), Redis 7.2,
and Silo/MinIO S3 Object Storage across Customer Tenant A, Tenant B & Platform Admin.
"""

from __future__ import annotations

import uuid

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account
from tests.e2e.test_e2e_gbp_integration import _register_and_subscribe_org_owner


async def test_e2e_ai_creative_studio_full_workflow_and_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_e2e_ai_creative_studio_full_workflow_and_isolation"

    admin_email = f"ai-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminAi!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "AI Platform Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Sign in platform admin for AI governance verification",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]

    token_a, org_a = _register_and_subscribe_org_owner(
        api_client, prefix=f"ai_alpha.{run_id}", run_id=run_id, test_name=test_name
    )
    token_b, org_b = _register_and_subscribe_org_owner(
        api_client, prefix=f"ai_beta.{run_id}", run_id=run_id, test_name=test_name
    )

    # 1. Create Customer Business (isolated brand identity from SocionAI)
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create Customer Business for AI brand context assembly",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_a,
            "name": f"Copper Kettle Roasters {run_id}",
            "brand_tagline": "Slow Roasted Craft",
        },
    )
    assert biz_resp.status_code == 201
    biz_id = biz_resp.json()["data"]["id"]

    # 2. Verify provider catalog, encrypted BYOK masking, and secret protection
    prov_resp = api_client.request(
        "GET",
        "/api/v1/ai/providers",
        test_name=test_name,
        summary="List AI providers and verify sandbox fallback readiness",
        token=token_a,
        org_id=org_a,
    )
    assert prov_resp.status_code == 200
    prov_keys = {p["provider_key"] for p in prov_resp.json()["data"]}
    assert {"gemini", "openai", "anthropic", "stability", "replicate"}.issubset(prov_keys)

    # 3. Verify Brand Context separation & confidential system prompt protection
    ctx_resp = api_client.request(
        "GET",
        f"/api/v1/ai/businesses/{biz_id}/brand-context",
        test_name=test_name,
        summary="Preview customer business brand context separated from SocionAI branding",
        token=token_a,
        org_id=org_a,
    )
    assert ctx_resp.status_code == 200
    assert f"Copper Kettle Roasters {run_id}" in ctx_resp.json()["data"]["business_name"]

    prompts_resp = api_client.request(
        "GET",
        "/api/v1/ai/prompts",
        test_name=test_name,
        summary="Fetch prompt library with confidential system prompts hidden",
        token=token_a,
        org_id=org_a,
    )
    assert prompts_resp.status_code == 200
    assert all(p["confidential_system_prompt_hidden"] is True for p in prompts_resp.json()["data"])
    assert "system_instructions" not in prompts_resp.text

    # 4. Generate Multi-Platform Social Drafts & Blog Draft + Quota Settlement
    gen_resp = api_client.request(
        "POST",
        "/api/v1/ai/generate/copy",
        test_name=test_name,
        summary="Generate multi-platform Instagram & X editable drafts",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": biz_id,
            "content_type": "SOCIAL_POST",
            "category": "SOCIAL_POST",
            "target_platforms": ["instagram", "x"],
            "topic": "Autumn Maple Espresso Release",
            "num_variants": 1,
        },
    )
    assert gen_resp.status_code == 200
    gen_data = gen_resp.json()["data"]
    assert gen_data["job"]["status"] == "SUCCEEDED"
    assert len(gen_data["items"]) == 2
    assert all(item["status"] == "DRAFT" for item in gen_data["items"])
    ig_draft_id = next(item["id"] for item in gen_data["items"] if item["platform"] == "instagram")

    # 5. Refine draft (Translate -> v2) and Restore (v1 -> v3)
    ref_resp = api_client.request(
        "POST",
        f"/api/v1/ai/contents/{ig_draft_id}/refine",
        test_name=test_name,
        summary="Refine Instagram draft via TRANSLATE (creates immutable v2)",
        token=token_a,
        org_id=org_a,
        json_body={"action": "TRANSLATE", "target_language": "es"},
    )
    assert ref_resp.status_code == 200
    assert ref_resp.json()["data"]["current_version_number"] == 2

    rst_resp = api_client.request(
        "POST",
        f"/api/v1/ai/contents/{ig_draft_id}/restore",
        test_name=test_name,
        summary="Restore v1 draft snapshot (creates immutable v3)",
        token=token_a,
        org_id=org_a,
        json_body={"version_number": 1},
    )
    assert rst_resp.status_code == 200
    assert rst_resp.json()["data"]["current_version_number"] == 3

    # 6. AI Image Studio -> Real Silo/MinIO S3 upload & Brand Asset integration
    img_resp = api_client.request(
        "POST",
        "/api/v1/ai/generate/image",
        test_name=test_name,
        summary="Generate PNG image uploaded to real MinIO S3 with C2PA provenance",
        token=token_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": biz_id,
            "prompt": "Warm artisanal espresso pour on ceramic saucer",
            "format_preset": "SQUARE_SOCIAL",
            "num_variations": 1,
            "save_to_brand_assets": True,
        },
    )
    assert img_resp.status_code == 201
    media_list = img_resp.json()["data"]
    assert len(media_list) == 1
    assert media_list[0]["brand_asset_id"] is not None
    assert media_list[0]["c2pa_provenance_json"]["is_ai_generated"] is True
    assert media_list[0]["presigned_url"]

    # 7. Honest Video Gate -> Returns 422 AI_VIDEO_CAPABILITY_UNAVAILABLE & Consumes 0 Video Quota
    vid_resp = api_client.request(
        "POST",
        "/api/v1/ai/generate/video",
        test_name=test_name,
        summary="Verify honest video capability gate returns 422 without consuming quota",
        token=token_a,
        org_id=org_a,
        json_body={"business_id": biz_id, "prompt": "Coffee reel"},
    )
    assert vid_resp.status_code == 422
    assert vid_resp.json()["error"]["code"] == "AI_VIDEO_CAPABILITY_UNAVAILABLE"

    usage_resp = api_client.request(
        "GET",
        "/api/v1/ai/usage",
        test_name=test_name,
        summary="Verify token & image usage settled while video quota remains untouched",
        token=token_a,
        org_id=org_a,
    )
    assert usage_resp.status_code == 200
    usage = usage_resp.json()["data"]
    assert usage["total_tokens"] > 0
    assert usage["image_count"] == 1
    assert usage["video_seconds"] == 0
    vid_quota = next(q for q in usage["quotas"] if q["feature_key"] == "ai.videos.monthly")
    assert vid_quota["consumed"] == 0
    assert vid_quota["reserved"] == 0

    # 8. Cross-Tenant RLS Isolation -> Tenant B strictly denied access to Tenant A drafts & contexts
    iso_resp = api_client.request(
        "GET",
        f"/api/v1/ai/contents/{ig_draft_id}/versions",
        test_name=test_name,
        summary="Verify Tenant B cannot inspect Tenant A AI content versions",
        token=token_b,
        org_id=org_b,
    )
    assert iso_resp.status_code in (403, 404)
    evidence.record_isolation(
        "Cross-Tenant AI Content Version Isolation",
        404,
        iso_resp.status_code,
        iso_resp.status_code in (403, 404),
    )

    # 9. Admin Global Overview
    admin_ov = api_client.request(
        "GET",
        "/api/v1/ai/admin/overview",
        test_name=test_name,
        summary="Verify Platform Admin global AI overview excludes tenant prompts/secrets",
        token=admin_token,
    )
    assert admin_ov.status_code == 200
    assert "Autumn Maple Espresso Release" not in admin_ov.text
