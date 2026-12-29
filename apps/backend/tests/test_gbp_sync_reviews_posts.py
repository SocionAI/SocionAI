"""
Test Suite: Google Business Profile Domain Sync Engine, Business Info Diff/Sync,
Reviews & Replies, Local Posts Scheduling, Automatic 401 Token Refresh & API Endpoints.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.entitlements import EntitlementDecision
from app.main import app
from app.modules.business.models import BusinessOperatingHours, BusinessSpecialHours
from app.modules.integrations.gbp import service as gbp_service
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
from app.modules.integrations.gbp.client import GBPProviderException
from app.modules.integrations.gbp.models import (
    GBPPostStatus,
    GBPReviewReplyStatus,
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleBusinessPost,
    GoogleBusinessReview,
)
from app.modules.integrations.gbp.schemas import GBPPostCreateRequestDTO
from app.modules.integrations.gbp.sync_engine import (
    apply_import_to_socionai,
    build_google_patch_payload,
    compute_location_diff,
    gbp_regular_to_socionai_hours,
    socionai_hours_to_gbp_regular,
)
from tests.business_helpers import create_mock_business, create_mock_location
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_credential,
    create_mock_oauth_config,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def _create_mock_gbp_entities(
    *,
    org_id: uuid.UUID,
    conn_id: uuid.UUID,
    ext_account_id: uuid.UUID | None = None,
    is_verified: bool = True,
) -> tuple[GoogleBusinessAccount, GoogleBusinessLocation]:
    now = datetime.now(timezone.utc)
    acct = GoogleBusinessAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        external_account_id=ext_account_id,
        google_account_name="accounts/100abc01",
        account_name="SocionAI Locations",
        account_type="LOCATION_GROUP",
        last_discovered_at=now,
    )
    loc = GoogleBusinessLocation(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        gbp_account_id=acct.id,
        external_account_id=ext_account_id,
        google_location_name="locations/gbp-abc-hq",
        google_v4_location_path="accounts/100abc01/locations/gbp-abc-hq",
        place_id="ChIJ_test_1",
        title="Google HQ Title",
        language_code="en",
        primary_phone="+1-212-555-9999",
        additional_phones=[],
        website_uri="https://google-cached.example.com",
        profile_description="Google profile description",
        address_payload={
            "regionCode": "US",
            "administrativeArea": "NY",
            "locality": "New York",
            "postalCode": "10018",
            "addressLines": ["350 5th Ave"],
        },
        latlng_payload={},
        regular_hours_payload={
            "periods": [
                {
                    "openDay": "MONDAY",
                    "openTime": {"hours": 9, "minutes": 0},
                    "closeDay": "MONDAY",
                    "closeTime": {"hours": 18, "minutes": 0},
                }
            ]
        },
        special_hours_payload={"specialHourPeriods": []},
        categories_payload={"primaryCategory": {"displayName": "Marketing agency"}},
        service_items_payload=[],
        attributes_payload=[],
        verification_status="VERIFIED" if is_verified else "UNVERIFIED",
        voice_of_merchant_state="COMPLIANT" if is_verified else "UNVERIFIED",
        is_verified=is_verified,
        is_suspended=False,
        is_duplicate=False,
        can_modify_info=is_verified,
        can_reply_reviews=is_verified,
        can_publish_posts=is_verified,
        has_pending_edits=False,
    )
    loc.created_at = now
    loc.updated_at = now
    return acct, loc


@pytest.mark.asyncio
async def test_gbp_diff_hours_conversion_and_patch_payload_rules() -> None:
    org = create_mock_organization()
    biz = create_mock_business(org.id, name="SocionAI HQ")
    biz.long_description = "SocionAI enterprise description"
    socionai_loc = create_mock_location(org.id, biz.id, name="SocionAI HQ Branch")
    socionai_loc.phone = "+1-212-555-0100"
    socionai_loc.website = "https://socionai.example.com"

    op_hours = [
        BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=socionai_loc.id,
            day_of_week=0,
            period_index=0,
            open_time=time(8, 30),
            close_time=time(17, 30),
            is_closed=False,
            is_24_hours=False,
        )
    ]
    sp_hours = [
        BusinessSpecialHours(
            id=uuid.uuid4(),
            location_id=socionai_loc.id,
            specific_date=date(2026, 12, 25),
            is_closed=True,
        )
    ]
    gbp_reg = socionai_hours_to_gbp_regular(op_hours)
    assert gbp_reg["periods"][0]["openDay"] == "MONDAY"
    assert gbp_reg["periods"][0]["openTime"] == {"hours": 8, "minutes": 30}
    roundtrip = gbp_regular_to_socionai_hours(socionai_loc.id, gbp_reg)
    assert roundtrip[0].day_of_week == 0
    assert roundtrip[0].open_time == time(8, 30)

    provider = create_mock_provider("google_business_profile")
    conn = create_mock_connection(organization_id=org.id, provider=provider, business_id=biz.id)
    _, gbp_loc = _create_mock_gbp_entities(org_id=org.id, conn_id=conn.id, is_verified=True)

    diffs, conflict_count = compute_location_diff(gbp_loc, biz, socionai_loc, op_hours, sp_hours)
    assert conflict_count >= 4
    diff_map = {d["field_key"]: d for d in diffs}
    assert diff_map["title"]["has_conflict"] is True
    assert diff_map["phoneNumbers"]["has_conflict"] is True
    assert diff_map["categories"]["is_writable_to_google"] is False

    # Building selective updateMask PATCH works cleanly when valid fields supplied
    payload, update_mask, _ = build_google_patch_payload(
        requested_fields=["title", "phoneNumbers", "specialHours"],
        gbp_loc=gbp_loc,
        business=biz,
        socionai_loc=socionai_loc,
        op_hours=op_hours,
        sp_hours=sp_hours,
    )
    assert set(update_mask) == {"title", "phoneNumbers", "specialHours"}
    assert payload["title"] == "SocionAI HQ Branch"

    # Special hours rejected when neither SocionAI nor GBP has regularHours
    gbp_loc.regular_hours_payload = {}
    with pytest.raises(GBPProviderException) as sp_exc:
        build_google_patch_payload(
            requested_fields=["specialHours"],
            gbp_loc=gbp_loc,
            business=biz,
            socionai_loc=socionai_loc,
            op_hours=[],
            sp_hours=sp_hours,
        )
    assert sp_exc.value.code == "GBP_REGULAR_HOURS_REQUIRED"

    # Import from GBP updates SocionAI models selectively
    mock_db = create_mock_db_session()
    applied, _ = await apply_import_to_socionai(
        mock_db,
        requested_fields=["title", "phoneNumbers"],
        gbp_loc=gbp_loc,
        business=biz,
        socionai_loc=socionai_loc,
    )
    assert applied == ["title", "phoneNumbers"]
    assert socionai_loc.name == "Google HQ Title"
    assert socionai_loc.phone == "+1-212-555-9999"


def test_gbp_capabilities_and_unsupported_review_deletion_endpoint() -> None:
    client = TestClient(app)
    provider = create_mock_provider("google_business_profile")
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=provider),
        create_mock_result(scalars=provider.capabilities),
    ]

    user = create_mock_user()
    org = create_mock_organization()

    with fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=mock_db):
        caps_resp = client.get("/api/v1/integrations/google-business-profile/capabilities")
        assert caps_resp.status_code == 200
        caps = {c["capability_key"]: c for c in caps_resp.json()["data"]}
        assert caps["reviews.reply"]["is_supported"] is True
        assert caps["reviews.delete"]["is_supported"] is False
        assert caps["qa.read"]["is_supported"] is False
        assert "November 3, 2025" in (caps["qa.read"]["limitations"] or "")

        del_rev_resp = client.delete(
            f"/api/v1/integrations/google-business-profile/reviews/{uuid.uuid4()}"
        )
        assert del_rev_resp.status_code == 400
        assert del_rev_resp.json()["error"]["code"] == "UNSUPPORTED_OPERATION"


def test_gbp_reviews_reply_edit_delete_and_unverified_guard() -> None:
    client = TestClient(app)
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("google_business_profile")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    cred = create_mock_credential(organization_id=org.id, connection_id=conn.id)
    _, verified_loc = _create_mock_gbp_entities(org_id=org.id, conn_id=conn.id, is_verified=True)
    _, unverified_loc = _create_mock_gbp_entities(org_id=org.id, conn_id=conn.id, is_verified=False)

    review = GoogleBusinessReview(
        id=uuid.uuid4(),
        organization_id=org.id,
        gbp_location_id=verified_loc.id,
        google_review_name=f"{verified_loc.google_v4_location_path}/reviews/r1",
        review_id="r1",
        reviewer_display_name="Marcus Vance",
        is_anonymous=False,
        star_rating="TWO",
        numeric_rating=2,
        comment="Opening hours differed.",
        has_reply=False,
        reply_status=GBPReviewReplyStatus.UNREPLIED.value,
        raw_payload={},
    )
    unverified_review = GoogleBusinessReview(
        id=uuid.uuid4(),
        organization_id=org.id,
        gbp_location_id=unverified_loc.id,
        google_review_name=f"{unverified_loc.google_v4_location_path}/reviews/r2",
        review_id="r2",
        reviewer_display_name="Test Unverified",
        is_anonymous=False,
        star_rating="FIVE",
        numeric_rating=5,
        comment="Great!",
        has_reply=False,
        reply_status=GBPReviewReplyStatus.UNREPLIED.value,
        raw_payload={},
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # 1. PUT reply on verified review -> succeeds
        create_mock_result(scalar=review),
        create_mock_result(scalar=verified_loc),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=None),  # active mapping
        create_mock_result(scalar=provider),
        create_mock_result(scalar=None),  # rate limit state
        create_mock_result(scalar=cred),
        # 2. DELETE reply -> succeeds
        create_mock_result(scalar=review),
        create_mock_result(scalar=verified_loc),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=None),  # active mapping
        create_mock_result(scalar=provider),
        create_mock_result(scalar=None),  # rate limit state
        create_mock_result(scalar=cred),
        # 3. PUT reply on unverified review -> blocked 403 LOCATION_NOT_VERIFIED
        create_mock_result(scalar=unverified_review),
        create_mock_result(scalar=unverified_loc),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=None),
        create_mock_result(scalar=provider),
        create_mock_result(scalar=None),
        create_mock_result(scalar=cred),
    ]

    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=mock_db),
        patch(
            "app.modules.integrations.gbp.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED",
                message="OK",
                feature_key="gbp.reviews.reply",
                is_unlimited=True,
            ),
        ),
    ):
        resp_put = client.put(
            f"/api/v1/integrations/google-business-profile/reviews/{review.id}/reply",
            json={"comment": "Apologies, Saturday hours have been updated across Maps!"},
        )
        assert resp_put.status_code == 200
        assert resp_put.json()["data"]["has_reply"] is True
        assert resp_put.json()["data"]["reply_status"] == "REPLIED"

        resp_del = client.delete(
            f"/api/v1/integrations/google-business-profile/reviews/{review.id}/reply"
        )
        assert resp_del.status_code == 200
        assert resp_del.json()["data"]["has_reply"] is False
        assert resp_del.json()["data"]["reply_status"] == "DELETED"

        resp_unverified = client.put(
            f"/api/v1/integrations/google-business-profile/reviews/{unverified_review.id}/reply",
            json={"comment": "Trying on unverified location"},
        )
        assert resp_unverified.status_code == 403
        assert resp_unverified.json()["error"]["code"] == "LOCATION_NOT_VERIFIED"


@pytest.mark.asyncio
async def test_gbp_local_posts_scheduling_dispatch_and_401_token_refresh() -> None:
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("google_business_profile")
    oauth_cfg = create_mock_oauth_config(provider.id)
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    cred = create_mock_credential(organization_id=org.id, connection_id=conn.id)
    _, loc = _create_mock_gbp_entities(org_id=org.id, conn_id=conn.id, is_verified=True)

    # First, unsupported Product post topicType is rejected before network call
    mock_db = create_mock_db_session()
    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=mock_db) as (
            _,
            tenant_ctx,
        ),
    ):
        with pytest.raises(GBPProviderException) as topic_exc:
            await gbp_service.create_post(
                mock_db,
                dto=GBPPostCreateRequestDTO(
                    gbp_location_id=loc.id,
                    topic_type="PRODUCT",
                    summary="Unsupported product post",
                ),
                tenant_context=tenant_ctx,
            )
        assert topic_exc.value.code == "UNSUPPORTED_OPERATION"

    # Second, scheduled post dispatch publishes due scheduled posts AND recovers from 401 via refresh
    due_post = GoogleBusinessPost(
        id=uuid.uuid4(),
        organization_id=org.id,
        gbp_location_id=loc.id,
        topic_type="OFFER",
        summary="20% Off Annual Audit",
        language_code="en",
        scheduled_for=datetime.now(timezone.utc) - timedelta(minutes=2),
        media_items=[],
        status=GBPPostStatus.SCHEDULED.value,
    )
    due_post.created_at = datetime.now(timezone.utc)
    due_post.updated_at = datetime.now(timezone.utc)

    call_count = {"posts_create": 0, "oauth_refresh": 0}

    def refresh_and_publish_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "oauth2.googleapis.com/token" in url:
            call_count["oauth_refresh"] += 1
            return httpx.Response(
                200,
                json={
                    "access_token": "live_fresh_token_123",
                    "refresh_token": "live_refresh_token_123",
                    "expires_in": 3600,
                    "scope": "https://www.googleapis.com/auth/business.manage",
                },
            )
        if "/localPosts" in url and request.method == "POST":
            call_count["posts_create"] += 1
            if call_count["posts_create"] == 1:
                return httpx.Response(
                    401,
                    json={"error": {"status": "UNAUTHENTICATED", "message": "Token expired"}},
                )
            return httpx.Response(
                200,
                json={
                    "name": f"{loc.google_v4_location_path}/localPosts/scheduled_p1",
                    "state": "LIVE",
                    "searchUrl": "https://local.google.com/place?post=scheduled_p1",
                },
            )
        return httpx.Response(404)

    live_adapter = GoogleBusinessProfileAdapter(
        sandbox_mode=False, transport=httpx.MockTransport(refresh_and_publish_handler)
    )
    mock_db_dispatch = create_mock_db_session()
    mock_db_dispatch.execute.side_effect = [
        create_mock_result(scalars=[due_post]),  # due scheduled posts
        create_mock_result(scalar=None),  # mapped business lookup for approval gate
        create_mock_result(scalars=[]),  # approval gate workflow lookup
        create_mock_result(scalar=None),  # approval gate instance lookup
        create_mock_result(scalar=loc),  # GoogleBusinessLocation lookup
        create_mock_result(scalar=conn),  # IntegrationConnection lookup
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=None),  # rate limit state
        create_mock_result(scalar=cred),  # initial access token
        create_mock_result(scalar=cred),  # refresh credential lookup after 401
        create_mock_result(scalars=[oauth_cfg]),  # _resolve_oauth_config
        create_mock_result(scalar=cred),  # store_credentials lookup
    ]

    summary = await gbp_service.dispatch_due_scheduled_posts(
        mock_db_dispatch, organization_id=org.id, adapter=live_adapter
    )
    assert summary["processed"] == 1
    assert summary["published_ids"] == [str(due_post.id)]
    assert due_post.status == GBPPostStatus.PUBLISHED.value
    assert call_count["oauth_refresh"] == 1
    assert call_count["posts_create"] == 2
