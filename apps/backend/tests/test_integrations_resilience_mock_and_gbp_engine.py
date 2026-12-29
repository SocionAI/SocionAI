"""
Comprehensive Tests for Integration Resilience (Error Classification, Backoff, Rate Limits,
Circuit Breakers), SandboxMockIntegrationAdapter (All 10 Providers), and GBP Sync Engine (Prompts 17-26).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.modules.business.models import (
    Business,
    BusinessLocation,
    BusinessOperatingHours,
    BusinessSpecialHours,
)
from app.modules.integrations.adapters.mock import SandboxMockIntegrationAdapter
from app.modules.integrations.gbp.client import GBPProviderException
from app.modules.integrations.gbp.models import (
    GBPVerificationStatus,
    GBPVoiceOfMerchantState,
    GoogleBusinessLocation,
)
from app.modules.integrations.gbp.sync_engine import (
    apply_import_to_socionai,
    build_google_patch_payload,
    compute_location_diff,
    socionai_hours_to_gbp_regular,
    socionai_special_hours_to_gbp,
    gbp_regular_to_socionai_hours,
    gbp_special_to_socionai_hours,
    parse_google_datetime,
    upsert_gbp_account,
    upsert_gbp_location,
)
from app.modules.integrations.models import CircuitState, ProviderKey, ProviderRateLimitState
from app.modules.integrations.resilience import (
    IntegrationRateLimitException,
    ProviderErrorCategory,
    build_rate_limit_bucket_key,
    check_and_consume_rate_limit,
    classify_provider_error,
    compute_backoff_seconds,
    record_rate_limit_outcome,
)
from tests.tenancy_helpers import create_mock_db_session, create_mock_result

# ── Error Classification & Exponential Backoff Tests ──────────────────────────


def test_classify_provider_error_all_categories() -> None:
    assert classify_provider_error(status_code=401) == (
        ProviderErrorCategory.PERMANENT_AUTH,
        False,
    )
    assert classify_provider_error(error_code="invalid_grant") == (
        ProviderErrorCategory.PERMANENT_AUTH,
        False,
    )
    assert classify_provider_error(message="OAuth token revoked by user") == (
        ProviderErrorCategory.PERMANENT_AUTH,
        False,
    )
    assert classify_provider_error(status_code=403) == (
        ProviderErrorCategory.PERMANENT_PERMISSION,
        False,
    )
    assert classify_provider_error(error_code="insufficient_scope") == (
        ProviderErrorCategory.PERMANENT_PERMISSION,
        False,
    )
    assert classify_provider_error(status_code=429) == (
        ProviderErrorCategory.RATE_LIMITED,
        True,
    )
    assert classify_provider_error(message="Too Many Requests from upstream") == (
        ProviderErrorCategory.RATE_LIMITED,
        True,
    )
    assert classify_provider_error(error_code="quotaExceeded") == (
        ProviderErrorCategory.QUOTA_EXHAUSTED,
        True,
    )
    assert classify_provider_error(status_code=400, message="Bad payload") == (
        ProviderErrorCategory.PERMANENT_BAD_REQUEST,
        False,
    )
    assert classify_provider_error(status_code=503, message="Backend down") == (
        ProviderErrorCategory.TRANSIENT,
        True,
    )


def test_compute_backoff_seconds_respects_bounds_and_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.modules.integrations.resilience.random.uniform", lambda _a, _b: 0.4)
    assert compute_backoff_seconds(1, base_seconds=2.0, max_seconds=60.0) == 2
    assert compute_backoff_seconds(3, base_seconds=2.0, max_seconds=60.0) == 8
    assert compute_backoff_seconds(10, base_seconds=2.0, max_seconds=30.0) == 30
    assert (
        compute_backoff_seconds(1, base_seconds=2.0, max_seconds=120.0, retry_after_seconds=45)
        == 45
    )


def test_build_rate_limit_bucket_key_scopes_per_tenant_and_connection() -> None:
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    conn_id = uuid.uuid4()
    k_org = build_rate_limit_bucket_key(org_a, "meta_facebook")
    k_conn = build_rate_limit_bucket_key(org_a, "meta_facebook", conn_id)
    k_other = build_rate_limit_bucket_key(org_b, "meta_facebook")
    assert k_org == f"rl:{org_a}:meta_facebook:org"
    assert k_conn == f"rl:{org_a}:meta_facebook:{conn_id}"
    assert k_org != k_other


# ── Per-Tenant Rate Limiting & Circuit Breaker State Machine Tests ───────────


@pytest.mark.asyncio
async def test_rate_limiter_creates_state_enforces_redis_limit_and_degrades_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    prov_id = uuid.uuid4()

    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    redis_mock = AsyncMock()
    redis_mock.incr = AsyncMock(side_effect=[1, 2, 3])
    redis_mock.expire = AsyncMock(return_value=True)
    redis_mock.ttl = AsyncMock(return_value=42)
    monkeypatch.setattr("app.modules.integrations.resilience.get_redis_client", lambda: redis_mock)

    state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=prov_id,
        provider_key="x",
        max_requests_per_window=2,
        window_seconds=60,
    )
    assert state.circuit_state == CircuitState.CLOSED.value
    assert state.remaining_requests == 1
    redis_mock.expire.assert_awaited_once()

    db.execute = AsyncMock(return_value=create_mock_result(scalar=state))
    state2 = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=prov_id,
        provider_key="x",
        max_requests_per_window=2,
    )
    assert state2.remaining_requests == 0

    with pytest.raises(IntegrationRateLimitException) as exc_info:
        await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=prov_id,
            provider_key="x",
            max_requests_per_window=2,
        )
    assert exc_info.value.status_code == 429
    assert exc_info.value.details["retry_after_seconds"] == 42

    # Redis outage must degrade gracefully instead of crashing caller
    redis_broken = AsyncMock()
    redis_broken.incr = AsyncMock(side_effect=RuntimeError("Redis unavailable"))
    monkeypatch.setattr(
        "app.modules.integrations.resilience.get_redis_client", lambda: redis_broken
    )
    degraded_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=prov_id,
        provider_key="x",
        max_requests_per_window=2,
    )
    assert degraded_state.id == state.id


@pytest.mark.asyncio
async def test_circuit_breaker_open_half_open_recovery_and_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    prov_id = uuid.uuid4()
    state = ProviderRateLimitState(
        id=uuid.uuid4(),
        organization_id=org_id,
        provider_id=prov_id,
        connection_id=None,
        bucket_key=build_rate_limit_bucket_key(org_id, "youtube"),
        limit_requests=60,
        remaining_requests=60,
        circuit_state=CircuitState.CLOSED.value,
        failure_count=0,
    )

    redis_ok = AsyncMock()
    redis_ok.incr = AsyncMock(return_value=1)
    redis_ok.expire = AsyncMock(return_value=True)
    monkeypatch.setattr("app.modules.integrations.resilience.get_redis_client", lambda: redis_ok)

    # 3 failures transition CLOSED -> OPEN
    for i in range(1, 4):
        await record_rate_limit_outcome(
            db,
            state,
            success=False,
            retry_after_seconds=30 if i == 3 else None,
            failure_threshold=3,
        )
    assert state.failure_count == 3
    assert state.circuit_state == CircuitState.OPEN.value
    assert state.circuit_opened_at is not None
    assert state.retry_after_until is not None

    # Active OPEN circuit blocks calls
    db.execute = AsyncMock(return_value=create_mock_result(scalar=state))
    with pytest.raises(IntegrationRateLimitException):
        await check_and_consume_rate_limit(
            db, organization_id=org_id, provider_id=prov_id, provider_key="youtube"
        )

    # Expired OPEN cooldown transitions to HALF_OPEN, while active Retry-After still blocks
    state.circuit_opened_at = datetime.now(timezone.utc) - timedelta(seconds=120)
    with pytest.raises(IntegrationRateLimitException) as retry_exc:
        await check_and_consume_rate_limit(
            db, organization_id=org_id, provider_id=prov_id, provider_key="youtube"
        )
    assert "Retry-After" in retry_exc.value.message
    assert state.circuit_state == CircuitState.HALF_OPEN.value

    # Clear Retry-After and fail probe -> immediately re-OPENs
    state.retry_after_until = None
    await record_rate_limit_outcome(db, state, success=False, failure_threshold=5)
    assert state.circuit_state == CircuitState.OPEN.value

    # Recover cleanly after cooldown expires and probe succeeds
    state.circuit_opened_at = datetime.now(timezone.utc) - timedelta(seconds=120)
    probed = await check_and_consume_rate_limit(
        db, organization_id=org_id, provider_id=prov_id, provider_key="youtube"
    )
    assert probed.circuit_state == CircuitState.HALF_OPEN.value
    await record_rate_limit_outcome(db, probed, success=True, remaining_requests=59)
    assert probed.circuit_state == CircuitState.CLOSED.value
    assert probed.failure_count == 0
    assert probed.circuit_opened_at is None


# ── SandboxMockIntegrationAdapter Full 10-Provider Tests ─────────────────────


@pytest.mark.asyncio
async def test_sandbox_mock_adapter_covers_all_ten_providers_and_error_triggers() -> None:
    adapter = SandboxMockIntegrationAdapter()
    provider_keys = [p.value for p in ProviderKey]
    assert len(provider_keys) >= 10
    assert {
        "google_business_profile",
        "meta_facebook",
        "meta_instagram",
        "linkedin",
        "x",
        "youtube",
        "pinterest",
        "whatsapp_business",
        "google_ads",
        "google_analytics",
    }.issubset(set(provider_keys))

    for key in provider_keys:
        auth_url = adapter.get_authorization_url(
            provider_key=key,
            authorize_url=f"https://example.com/{key}/authorize",
            client_id="cid_123",
            redirect_uri="http://localhost:3001/oauth/callback",
            state="state_abc123",
            scopes=["read", "write"],
            code_challenge="challenge_xyz",
            nonce="nonce_001",
            extra_params={"prompt": "consent"},
        )
        assert "code_challenge=challenge_xyz" in auth_url
        assert "nonce=nonce_001" in auth_url
        assert "prompt=consent" in auth_url

        tokens = await adapter.exchange_authorization_code(
            provider_key=key,
            token_url=f"https://example.com/{key}/token",
            code="valid_code_123",
            redirect_uri="http://localhost:3001/oauth/callback",
            client_id="cid_123",
            client_secret="sec_123",
            scopes=["read", "write"],
        )
        assert tokens.access_token.startswith(f"mock_access_{key}_")

        accounts = await adapter.discover_accounts(
            provider_key=key,
            access_token=tokens.access_token,
            scopes=tokens.granted_scopes,
        )
        assert len(accounts) >= 1
        primary = await adapter.get_connected_account(
            provider_key=key,
            access_token=tokens.access_token,
            scopes=tokens.granted_scopes,
        )
        assert primary.provider_account_id == accounts[0].provider_account_id
        assert len(adapter.get_capabilities(key)) >= 1

        page1 = await adapter.fetch_sync_page(
            provider_key=key,
            access_token=tokens.access_token,
            resource_type="posts",
        )
        assert page1.has_more is True
        assert page1.next_cursor is not None
        page2 = await adapter.fetch_sync_page(
            provider_key=key,
            access_token=tokens.access_token,
            resource_type="posts",
            cursor=page1.next_cursor,
        )
        assert page2.has_more is False
        assert page2.next_cursor is None

    # Fallback for unknown provider key
    fallback = await adapter.discover_accounts(
        provider_key="custom_network", access_token="tok", scopes=["read"]
    )
    assert fallback[0].account_type == "GENERIC_ACCOUNT"

    # Error simulation & rate-limit triggers
    with pytest.raises(ValueError, match="invalid_grant"):
        await adapter.exchange_authorization_code(
            provider_key="meta_facebook",
            token_url="https://example.com/token",
            code="trigger_exchange_error",
            redirect_uri="http://localhost:3001/cb",
            client_id="cid",
            client_secret="sec",
        )

    rotated = await adapter.refresh_token(
        provider_key="x",
        token_url="https://example.com/token",
        refresh_token="ok_refresh_token",
        client_id="cid",
        client_secret="sec",
    )
    assert rotated.access_token.startswith("mock_rotated_access_x_")
    with pytest.raises(ValueError, match="revoked"):
        await adapter.refresh_token(
            provider_key="x",
            token_url="https://example.com/token",
            refresh_token="trigger_refresh_error",
            client_id="cid",
            client_secret="sec",
        )
    assert (
        await adapter.revoke_token(
            provider_key="x",
            revoke_url="https://example.com/revoke",
            token="tok",
            client_id="cid",
            client_secret="sec",
        )
        is True
    )

    rate_limited_page = await adapter.fetch_sync_page(
        provider_key="x",
        access_token="tok_simulate_rate_limit",
        resource_type="mentions",
    )
    assert rate_limited_page.retry_after_seconds == 60
    assert rate_limited_page.rate_limit_remaining == 0


def test_sandbox_mock_adapter_webhook_verification_cases() -> None:
    adapter = SandboxMockIntegrationAdapter()
    secret = "whsec_test_secret"
    payload = {
        "event_id": "evt_001",
        "event_type": "review.created",
        "account_id": "acct_99",
        "timestamp": "2026-11-29T00:00:00Z",
    }
    raw = json.dumps(payload).encode("utf-8")
    sig_hex = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()

    ok_prefixed = adapter.verify_webhook(
        provider_key="google_business_profile",
        payload_bytes=raw,
        headers={"X-Hub-Signature-256": f"sha256={sig_hex}"},
        signing_secret=secret,
    )
    assert ok_prefixed.is_valid is True
    assert ok_prefixed.route_key == "acct_99"
    assert ok_prefixed.event_timestamp == datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc)

    # Numeric epoch timestamp header + raw hex signature
    ok_epoch = adapter.verify_webhook(
        provider_key="meta_facebook",
        payload_bytes=raw,
        headers={"X-Webhook-Signature": sig_hex, "X-Webhook-Timestamp": "1795910400"},
        signing_secret=secret,
    )
    assert ok_epoch.is_valid is True
    assert ok_epoch.event_timestamp is not None

    bad_sig = adapter.verify_webhook(
        provider_key="meta_facebook",
        payload_bytes=raw,
        headers={"X-Hub-Signature-256": "sha256=deadbeef"},
        signing_secret=secret,
    )
    assert bad_sig.is_valid is False
    assert "HMAC-SHA256" in (bad_sig.sanitized_reason or "")

    bad_json = adapter.verify_webhook(
        provider_key="meta_facebook",
        payload_bytes=b"{not-json",
        headers={},
        signing_secret=secret,
    )
    assert bad_json.is_valid is False
    assert bad_json.sanitized_reason == "Malformed JSON payload."


# ── GBP Sync Engine Hours, Diffs, PATCH Mask & Upsert Tests ──────────────────


def test_gbp_sync_engine_hours_roundtrip_and_datetime_parsing() -> None:
    assert parse_google_datetime("2026-11-29T10:15:30Z") == datetime(
        2026, 11, 29, 10, 15, 30, tzinfo=timezone.utc
    )
    assert parse_google_datetime("not-a-date") is None

    loc_id = uuid.uuid4()
    op_rows = [
        BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            day_of_week=0,
            period_index=0,
            open_time=time(9, 0),
            close_time=time(17, 30),
            is_closed=False,
            is_24_hours=False,
        ),
        BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            day_of_week=5,
            period_index=0,
            open_time=None,
            close_time=None,
            is_closed=False,
            is_24_hours=True,
        ),
        BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            day_of_week=6,
            period_index=0,
            open_time=None,
            close_time=None,
            is_closed=True,
            is_24_hours=False,
        ),
    ]
    google_reg = socionai_hours_to_gbp_regular(op_rows)
    assert len(google_reg["periods"]) == 2
    assert google_reg["periods"][0]["openDay"] == "MONDAY"
    assert google_reg["periods"][1]["closeTime"] == {"hours": 24, "minutes": 0}

    roundtripped = gbp_regular_to_socionai_hours(loc_id, google_reg)
    assert len(roundtripped) == 2
    assert roundtripped[0].open_time == time(9, 0)
    assert roundtripped[1].is_24_hours is True

    special_rows = [
        BusinessSpecialHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            specific_date=date(2026, 12, 25),
            is_closed=True,
            open_time=None,
            close_time=None,
        ),
        BusinessSpecialHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            specific_date=date(2026, 12, 31),
            is_closed=False,
            open_time=time(10, 0),
            close_time=time(14, 0),
        ),
    ]
    g_sp = socionai_special_hours_to_gbp(special_rows)
    assert len(g_sp["specialHourPeriods"]) == 2
    assert g_sp["specialHourPeriods"][0]["closed"] is True
    rt_sp = gbp_special_to_socionai_hours(loc_id, g_sp)
    assert len(rt_sp) == 2
    assert rt_sp[1].open_time == time(10, 0)


def test_gbp_compute_diff_and_patch_payload_guards() -> None:
    org_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    biz = Business(
        id=uuid.uuid4(),
        organization_id=org_id,
        name="SocionAI Roasters",
        slug="socionai-roasters",
        business_type="CAFE",
        country="US",
        phone="+15550101",
        website="https://socionairoasters.example.com",
        short_description="Artisan coffee",
    )
    socionai_loc = BusinessLocation(
        id=loc_id,
        business_id=biz.id,
        organization_id=org_id,
        name="SocionAI Midtown",
        country="US",
        state="NY",
        city="New York",
        postal_code="10001",
        address_line1="100 5th Ave",
        phone="+15550199",
        website="https://socionairoasters.example.com/midtown/",
    )
    gbp_loc = GoogleBusinessLocation(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=uuid.uuid4(),
        gbp_account_id=uuid.uuid4(),
        google_location_name="locations/999",
        title="Old Coffee Name",
        primary_phone="+15550000",
        website_uri="https://oldsite.example.com",
        profile_description="Old description",
        address_payload={
            "regionCode": "US",
            "administrativeArea": "NY",
            "locality": "New York",
            "postalCode": "10002",
            "addressLines": ["200 Broadway"],
        },
        regular_hours_payload={"periods": []},
        special_hours_payload={"specialHourPeriods": []},
        categories_payload={"primaryCategory": {"displayName": "Coffee shop"}},
        is_verified=False,
        is_suspended=False,
    )
    op_rows = [
        BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=loc_id,
            day_of_week=0,
            period_index=0,
            open_time=time(8, 0),
            close_time=time(18, 0),
            is_closed=False,
            is_24_hours=False,
        )
    ]

    items, conflicts = compute_location_diff(gbp_loc, biz, socionai_loc, op_rows, [])
    assert conflicts >= 5
    title_item = next(i for i in items if i["field_key"] == "title")
    assert title_item["is_writable_to_google"] is False
    assert "Google-verified" in (title_item["restriction_note"] or "")

    # Disallowed field raises GBPProviderException
    with pytest.raises(GBPProviderException) as mask_exc:
        build_google_patch_payload(
            requested_fields=["invalid.readOnlyField"],
            gbp_loc=gbp_loc,
            business=biz,
            socionai_loc=socionai_loc,
            op_hours=op_rows,
            sp_hours=[],
        )
    assert mask_exc.value.code == "INVALID_UPDATE_MASK"

    # Special hours without regular hours raises GBPProviderException
    with pytest.raises(GBPProviderException) as sp_exc:
        build_google_patch_payload(
            requested_fields=["specialHours"],
            gbp_loc=gbp_loc,
            business=biz,
            socionai_loc=socionai_loc,
            op_hours=[],
            sp_hours=[],
        )
    assert sp_exc.value.code == "GBP_REGULAR_HOURS_REQUIRED"

    payload, mask, skipped = build_google_patch_payload(
        requested_fields=None,
        gbp_loc=gbp_loc,
        business=biz,
        socionai_loc=socionai_loc,
        op_hours=op_rows,
        sp_hours=[],
    )
    assert "title" in mask
    assert "phoneNumbers" in mask
    assert "storefrontAddress" in mask
    assert payload["title"] == "SocionAI Midtown"
    assert skipped == []


@pytest.mark.asyncio
async def test_gbp_apply_import_and_upserts() -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    conn_id = uuid.uuid4()
    acct_id = uuid.uuid4()
    loc_id = uuid.uuid4()

    biz = Business(
        id=uuid.uuid4(),
        organization_id=org_id,
        name="Temp",
        slug="temp",
        business_type="RETAIL",
        country="US",
    )
    socionai_loc = BusinessLocation(
        id=loc_id,
        business_id=biz.id,
        organization_id=org_id,
        name="Temp Loc",
        country="US",
        city="NYC",
        address_line1="1 St",
    )
    gbp_loc = GoogleBusinessLocation(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        gbp_account_id=acct_id,
        google_location_name="locations/123",
        title="Verified GBP Store",
        primary_phone="+15550909",
        website_uri="https://verified.example.com",
        profile_description="Updated from GBP",
        address_payload={
            "regionCode": "US",
            "administrativeArea": "CA",
            "locality": "San Francisco",
            "postalCode": "94105",
            "addressLines": ["500 Market St", "Suite 2"],
        },
        regular_hours_payload={
            "periods": [
                {
                    "openDay": "MONDAY",
                    "openTime": {"hours": 9, "minutes": 0},
                    "closeDay": "MONDAY",
                    "closeTime": {"hours": 17, "minutes": 0},
                }
            ]
        },
        special_hours_payload={
            "specialHourPeriods": [
                {
                    "startDate": {"year": 2026, "month": 1, "day": 1},
                    "closed": True,
                }
            ]
        },
    )
    db.execute = AsyncMock(return_value=create_mock_result())
    applied, skipped = await apply_import_to_socionai(
        db,
        requested_fields=None,
        gbp_loc=gbp_loc,
        business=biz,
        socionai_loc=socionai_loc,
    )
    assert set(applied) == {
        "title",
        "phoneNumbers",
        "websiteUri",
        "profile.description",
        "storefrontAddress",
        "regularHours",
        "specialHours",
    }
    assert skipped == []
    assert socionai_loc.city == "San Francisco"
    assert biz.long_description == "Updated from GBP"

    # Upsert GBP Account (create then update)
    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    acct = await upsert_gbp_account(
        db,
        organization_id=org_id,
        connection_id=conn_id,
        raw_account={
            "name": "accounts/111",
            "accountName": "SocionAI Group",
            "type": "LOCATION_GROUP",
        },
    )
    assert acct.google_account_name == "accounts/111"

    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    created_loc = await upsert_gbp_location(
        db,
        organization_id=org_id,
        connection_id=conn_id,
        gbp_account=acct,
        raw_loc={
            "name": "locations/555",
            "title": "Shop 555",
            "verificationStatus": GBPVerificationStatus.VERIFIED.value,
            "voiceOfMerchantState": GBPVoiceOfMerchantState.COMPLIANT.value,
        },
    )
    assert created_loc.is_verified is True
    assert created_loc.can_publish_posts is True
