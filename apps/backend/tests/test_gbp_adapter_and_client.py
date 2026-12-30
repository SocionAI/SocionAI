"""
Tests for Google Business Profile (GBP) HTTP Client, Error Translation,
SSRFs, Adapter Capabilities, Sandbox Simulation, and Pub/Sub Webhooks.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone
from urllib.parse import unquote

import httpx
import pytest

from app.core.ssrf import SSRFBlockedException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
from app.modules.integrations.gbp.client import GBPHttpClient, GBPProviderException


@pytest.mark.asyncio
async def test_gbp_http_client_calls_verified_official_endpoints() -> None:
    recorded_calls: list[tuple[str, str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_calls.append((request.method, str(request.url), dict(request.headers)))
        url_str = str(request.url)
        if "mybusinessaccountmanagement.googleapis.com/v1/accounts" in url_str:
            return httpx.Response(
                200,
                json={
                    "accounts": [
                        {
                            "name": "accounts/123456",
                            "accountName": "SocionAI Live Group",
                            "type": "LOCATION_GROUP",
                        }
                    ]
                },
            )
        if "mybusinessbusinessinformation.googleapis.com/v1/accounts/123456/locations" in url_str:
            return httpx.Response(
                200,
                json={
                    "locations": [
                        {
                            "name": "locations/987654",
                            "title": "SocionAI Midtown",
                            "metadata": {"locationVerified": True, "placeId": "ChIJ_live"},
                        }
                    ]
                },
            )
        if (
            "mybusinessbusinessinformation.googleapis.com/v1/locations/987654" in url_str
            and request.method == "PATCH"
        ):
            decoded_url = unquote(url_str)
            assert "updateMask=title,websiteUri" in decoded_url
            assert "validateOnly=true" in decoded_url
            return httpx.Response(
                200, json={"name": "locations/987654", "title": "SocionAI Updated"}
            )
        if "mybusiness.googleapis.com/v4/accounts/123456/locations/987654/reviews" in url_str:
            if request.method == "GET":
                return httpx.Response(
                    200,
                    json={
                        "reviews": [
                            {
                                "name": "accounts/123456/locations/987654/reviews/r1",
                                "reviewId": "r1",
                                "starRating": "FIVE",
                                "comment": "Great team!",
                            }
                        ]
                    },
                )
            if url_str.endswith("/r1/reply") and request.method == "PUT":
                return httpx.Response(
                    200, json={"comment": "Thanks!", "updateTime": "2026-11-25T08:00:00Z"}
                )
            if url_str.endswith("/r1/reply") and request.method == "DELETE":
                return httpx.Response(200, json={})
        if "mybusiness.googleapis.com/v4/accounts/123456/locations/987654/localPosts" in url_str:
            return httpx.Response(
                200,
                json={
                    "name": "accounts/123456/locations/987654/localPosts/p1",
                    "topicType": "STANDARD",
                    "summary": "Live update",
                    "state": "LIVE",
                },
            )
        if (
            "mybusinessnotifications.googleapis.com/v1/accounts/123456/notificationSetting"
            in url_str
        ):
            return httpx.Response(
                200,
                json={
                    "name": "accounts/123456/notificationSetting",
                    "pubsubTopic": "projects/socionai/topics/gbp-events",
                    "notificationTypes": ["NEW_REVIEW", "UPDATED_REVIEW"],
                },
            )
        return httpx.Response(
            404, json={"error": {"status": "NOT_FOUND", "message": "Unhandled mock route"}}
        )

    transport = httpx.MockTransport(handler)
    client = GBPHttpClient(transport=transport)
    adapter = GoogleBusinessProfileAdapter(sandbox_mode=False, transport=transport)

    accts = await adapter.fetch_gbp_accounts(access_token="live_tok")
    assert len(accts) == 1
    assert accts[0]["name"] == "accounts/123456"

    locs = await adapter.fetch_gbp_locations(
        access_token="live_tok", account_name="accounts/123456"
    )
    assert len(locs) == 1
    assert locs[0]["v4_path"] == "accounts/123456/locations/987654"

    patched = await adapter.patch_gbp_location(
        access_token="live_tok",
        location_name="locations/987654",
        payload={"title": "SocionAI Updated", "websiteUri": "https://socionai.example.com"},
        update_mask=["title", "websiteUri"],
        validate_only=True,
        is_verified=True,
    )
    assert patched["title"] == "SocionAI Updated"

    revs = await adapter.fetch_gbp_reviews(
        access_token="live_tok", v4_location_path="accounts/123456/locations/987654"
    )
    assert len(revs) == 1

    reply = await adapter.reply_to_review(
        access_token="live_tok",
        v4_review_name="accounts/123456/locations/987654/reviews/r1",
        comment="Thanks!",
        is_verified=True,
    )
    assert reply["comment"] == "Thanks!"

    assert (
        await adapter.delete_review_reply(
            access_token="live_tok",
            v4_review_name="accounts/123456/locations/987654/reviews/r1",
            is_verified=True,
        )
        is True
    )

    post = await adapter.create_local_post(
        access_token="live_tok",
        v4_location_path="accounts/123456/locations/987654",
        payload={"topicType": "STANDARD", "summary": "Live update"},
        is_verified=True,
    )
    assert post["name"].endswith("/localPosts/p1")

    notification_cfg = await client.update_notification_setting(
        "live_tok",
        account_name="accounts/123456",
        pubsub_topic="projects/socionai/topics/gbp-events",
        notification_types=["NEW_REVIEW", "UPDATED_REVIEW"],
    )
    assert notification_cfg["pubsubTopic"] == "projects/socionai/topics/gbp-events"
    assert len(recorded_calls) == 8


@pytest.mark.asyncio
async def test_gbp_error_translation_for_0_qpm_workspace_403_revoked_and_ssrf() -> None:
    scenario = {"mode": "zero_qpm"}

    def handler(request: httpx.Request) -> httpx.Response:
        if scenario["mode"] == "zero_qpm":
            return httpx.Response(
                429,
                headers={"Retry-After": "1800"},
                json={
                    "error": {
                        "code": 429,
                        "status": "RESOURCE_EXHAUSTED",
                        "message": "Quota exceeded for quota metric 'Queries' and limit '0 queries per minute'.",
                    }
                },
            )
        if scenario["mode"] == "workspace_disabled":
            return httpx.Response(
                403,
                json={
                    "error": {
                        "code": 403,
                        "status": "PERMISSION_DENIED",
                        "message": "Google Business Profile service not enabled by Workspace admin.",
                    }
                },
            )
        if scenario["mode"] == "revoked":
            return httpx.Response(
                401,
                json={
                    "error": {"code": 401, "status": "UNAUTHENTICATED", "message": "invalid_grant"}
                },
            )
        return httpx.Response(200, json={})

    client = GBPHttpClient(transport=httpx.MockTransport(handler))

    with pytest.raises(GBPProviderException) as qpm_exc:
        await client.list_accounts("tok")
    assert qpm_exc.value.code == "QUOTA_EXCEEDED_0_QPM"
    assert qpm_exc.value.retry_after_seconds == 1800

    scenario["mode"] = "workspace_disabled"
    with pytest.raises(GBPProviderException) as ws_exc:
        await client.list_accounts("tok")
    assert ws_exc.value.code == "WORKSPACE_ADMIN_DISABLED"

    scenario["mode"] = "revoked"
    with pytest.raises(GBPProviderException) as auth_exc:
        await client.list_accounts("tok")
    assert auth_exc.value.code == "OAUTH_REVOKED"

    # Read-only field in updateMask rejected locally before network dispatch
    with pytest.raises(GBPProviderException) as mask_exc:
        await client.patch_location(
            "tok", location_name="locations/1", payload={"metadata": {}}, update_mask=["metadata"]
        )
    assert mask_exc.value.code == "INVALID_UPDATE_MASK"

    # Discontinued Q&A notifications rejected locally
    with pytest.raises(GBPProviderException) as qa_exc:
        await client.update_notification_setting(
            "tok",
            account_name="accounts/1",
            pubsub_topic="projects/p/topics/t",
            notification_types=["NEW_QUESTION"],
        )
    assert qa_exc.value.code == "UNSUPPORTED_OPERATION"

    # SSRF defense blocks internal/metadata URLs in GBP media uploads
    with pytest.raises(SSRFBlockedException):
        await client.create_media_from_url(
            "tok",
            v4_location_path="accounts/1/locations/2",
            payload={
                "mediaFormat": "PHOTO",
                "sourceUrl": "https://169.254.169.254/latest/meta-data",
            },
        )


def test_gbp_pubsub_webhook_verification_and_qa_rejection() -> None:
    adapter = get_integration_adapter("google_business_profile")
    assert isinstance(adapter, GoogleBusinessProfileAdapter)

    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    secret = "pubsub_test_hmac_secret"

    # 1. Valid Pub/Sub NEW_REVIEW envelope signed via HMAC for local verification
    inner = {
        "account": "accounts/100abc01",
        "location": "accounts/100abc01/locations/gbp-123-hq",
        "type": "NEW_REVIEW",
    }
    envelope = {
        "subscription": "projects/socionai/subscriptions/gbp-sub",
        "message": {
            "messageId": "msg-gbp-1001",
            "publishTime": now_iso,
            "data": base64.b64encode(json.dumps(inner).encode("utf-8")).decode("utf-8"),
        },
    }
    raw_bytes = json.dumps(envelope).encode("utf-8")
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()

    verified = adapter.verify_webhook(
        provider_key="google_business_profile",
        payload_bytes=raw_bytes,
        headers={"x-hub-signature-256": sig},
        signing_secret=secret,
    )
    assert verified.is_valid is True
    assert verified.event_id == "msg-gbp-1001"
    assert verified.event_type == "NEW_REVIEW"
    assert verified.route_key == "projects/socionai/subscriptions/gbp-sub"

    # 2. Discontinued Q&A Pub/Sub notification is rejected explicitly
    qa_inner = {"account": "accounts/100abc01", "type": "NEW_QUESTION"}
    qa_env = {
        "subscription": "projects/socionai/subscriptions/gbp-sub",
        "message": {
            "messageId": "msg-gbp-qa",
            "publishTime": now_iso,
            "data": base64.b64encode(json.dumps(qa_inner).encode("utf-8")).decode("utf-8"),
        },
    }
    qa_bytes = json.dumps(qa_env).encode("utf-8")
    qa_sig = "sha256=" + hmac.new(secret.encode("utf-8"), qa_bytes, hashlib.sha256).hexdigest()

    rejected_qa = adapter.verify_webhook(
        provider_key="google_business_profile",
        payload_bytes=qa_bytes,
        headers={"x-hub-signature-256": qa_sig},
        signing_secret=secret,
    )
    assert rejected_qa.is_valid is False
    assert "discontinued" in (rejected_qa.sanitized_reason or "").lower()
