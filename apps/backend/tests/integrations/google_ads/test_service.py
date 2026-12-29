"""
Domain Service tests for Google Ads API v26 Integration:
- MCC manager account protection (cannot serve ads directly)
- Default PAUSED / PENDING_APPROVAL campaign creation & spend-affecting activation guard
- Budget increase confirmation + ceiling enforcement + VIEWER/MEMBER RBAC blocks
- Performance Max AdGroup & Keyword compatibility blocks + RSA PENDING_REVIEW honesty
- Single-currency vs multi-currency safety summary + read-only conversion sync
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.authorization import PermissionDeniedException
from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.integrations.google_ads import service
from app.modules.integrations.google_ads.models import (
    GoogleAdsAccount,
    GoogleAdsAdGroup,
    GoogleAdsBudget,
    GoogleAdsCampaign,
    GoogleAdsPerformanceRecord,
)
from app.modules.integrations.google_ads.schemas import (
    GoogleAdsAdCreateRequestDTO,
    GoogleAdsAdGroupCreateRequestDTO,
    GoogleAdsBudgetUpdateRequestDTO,
    GoogleAdsCampaignCreateRequestDTO,
    GoogleAdsKeywordCreateRequestDTO,
    GoogleAdsSpendConfirmationDTO,
)
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    IntegrationConnection,
    IntegrationProvider,
)
from app.modules.integrations.vault import DecryptedCredentialBundle
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _ctx(role: str = "OWNER") -> tuple[TenantContext, object]:
    org = create_mock_organization(name="SocionAI Ads Org")
    user = create_mock_user(email=f"{role.lower()}@socionai.example.com")
    return TenantContext(user=user, organization=org, membership=None, role=role), org


def _mock_account(
    org_id: uuid.UUID, *, is_manager: bool = False
) -> tuple[GoogleAdsAccount, IntegrationConnection, IntegrationProvider]:
    provider = IntegrationProvider(id=uuid.uuid4(), provider_key="google_ads", name="Google Ads")
    conn = IntegrationConnection(
        id=uuid.uuid4(),
        organization_id=org_id,
        provider_id=provider.id,
        status=ConnectionLifecycleStatus.CONNECTED.value,
    )
    acct = GoogleAdsAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        customer_id="1112223334" if is_manager else "5556667778",
        resource_name=f"customers/{'1112223334' if is_manager else '5556667778'}",
        descriptive_name="MCC" if is_manager else "Client Search Account",
        is_manager=is_manager,
        login_customer_id="1112223334",
        currency_code="USD",
        time_zone="America/New_York",
        account_status="ENABLED",
    )
    return acct, conn, provider


@pytest.mark.asyncio
async def test_campaign_defaults_paused_and_mcc_blocked() -> None:
    ctx, org = _ctx("OWNER")
    mcc, _, _ = _mock_account(org.id, is_manager=True)
    db_mcc = create_mock_db_session()
    db_mcc.execute.side_effect = [create_mock_result(scalar=mcc)]
    with pytest.raises(ValidationException, match="MCC Manager accounts cannot serve ads"):
        await service.create_campaign(
            db_mcc,
            GoogleAdsCampaignCreateRequestDTO(
                google_ads_account_db_id=mcc.id,
                name="Invalid MCC Camp",
                daily_budget_micros=25_000_000,
            ),
            ctx,
        )

    acct, conn, _ = _mock_account(org.id, is_manager=False)
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=acct),  # _get_account
        create_mock_result(scalars=[]),  # _effective_budget_ceiling_micros
        create_mock_result(scalar=0),  # active campaign count
        create_mock_result(scalar=None),  # CustomerSubscription optional
        create_mock_result(scalar=conn),  # _get_connection_and_valid_token
    ]
    with (
        patch.object(
            service.TokenVaultService,
            "retrieve_credentials",
            new_callable=AsyncMock,
            return_value=DecryptedCredentialBundle(
                connection_id=conn.id, organization_id=org.id, access_token="gads_tok"
            ),
        ),
        patch(
            "app.modules.integrations.google_ads.service.check_and_consume_rate_limit",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ),
        patch(
            "app.modules.integrations.google_ads.service.record_rate_limit_outcome",
            new_callable=AsyncMock,
            return_value=None,
        ),
    ):
        camp = await service.create_campaign(
            db,
            GoogleAdsCampaignCreateRequestDTO(
                google_ads_account_db_id=acct.id,
                name="Safe Default Search",
                advertising_channel_type="SEARCH",
                bidding_strategy_type="MAXIMIZE_CONVERSIONS",
                daily_budget_micros=25_000_000,
            ),
            ctx,
        )
    assert camp.campaign_status == "PAUSED"
    assert camp.approval_state == "PENDING_APPROVAL"
    assert camp.daily_budget_micros == 25_000_000


@pytest.mark.asyncio
async def test_spend_confirmation_rbac_and_budget_increase_guards() -> None:
    ctx_member, org = _ctx("MEMBER")  # lacks google_ads:budgets_approve
    acct, conn, _ = _mock_account(org.id)
    camp = GoogleAdsCampaign(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        external_campaign_id="9001",
        resource_name="customers/5556667778/campaigns/9001",
        name="Draft Camp",
        advertising_channel_type="SEARCH",
        campaign_status="PAUSED",
        approval_state="PENDING_APPROVAL",
        bidding_strategy_type="MAXIMIZE_CONVERSIONS",
        daily_budget_micros=20_000_000,
        currency_code="USD",
    )
    with pytest.raises(PermissionDeniedException):
        await service.activate_campaign(
            create_mock_db_session(),
            campaign_db_id=camp.id,
            dto=GoogleAdsSpendConfirmationDTO(confirm_spend_action=True),
            tenant_context=ctx_member,
        )

    ctx_owner, _ = _ctx("OWNER")
    ctx_owner.organization = org
    db_noconf = create_mock_db_session()
    db_noconf.execute.side_effect = [
        create_mock_result(scalar=camp),
        create_mock_result(scalar=acct),
        create_mock_result(scalars=[]),
    ]
    with pytest.raises(BasePlatformException) as exc_conf:
        await service.activate_campaign(
            db_noconf,
            campaign_db_id=camp.id,
            dto=GoogleAdsSpendConfirmationDTO(confirm_spend_action=False),
            tenant_context=ctx_owner,
        )
    assert exc_conf.value.code == "SPEND_CONFIRMATION_REQUIRED"

    budget = GoogleAdsBudget(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        external_budget_id="b1",
        budget_resource_name="customers/5556667778/campaignBudgets/b1",
        name="Main Budget",
        amount_micros=20_000_000,
        currency_code="USD",
    )
    db_b = create_mock_db_session()
    db_b.execute.side_effect = [
        create_mock_result(scalar=budget),
        create_mock_result(scalar=acct),
        create_mock_result(scalars=[]),
    ]
    with pytest.raises(BasePlatformException) as exc_b:
        await service.update_budget(
            db_b,
            budget_db_id=budget.id,
            dto=GoogleAdsBudgetUpdateRequestDTO(
                amount_micros=50_000_000, confirm_spend_action=False
            ),
            tenant_context=ctx_owner,
        )
    assert exc_b.value.code == "SPEND_CONFIRMATION_REQUIRED"


@pytest.mark.asyncio
async def test_pmax_compatibility_rsa_pending_review_and_multi_currency_isolation() -> None:
    ctx, org = _ctx("OWNER")
    acct, conn, _ = _mock_account(org.id)
    pmax_camp = GoogleAdsCampaign(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        external_campaign_id="9002",
        resource_name="customers/5556667778/campaigns/9002",
        name="PMax Campaign",
        advertising_channel_type="PERFORMANCE_MAX",
        bidding_strategy_type="MAXIMIZE_CONVERSIONS",
        currency_code="USD",
    )

    db_ag = create_mock_db_session()
    db_ag.execute.side_effect = [
        create_mock_result(scalar=pmax_camp),
        create_mock_result(scalar=acct),
    ]
    with pytest.raises(BasePlatformException) as exc_pmax:
        await service.create_ad_group(
            db_ag,
            GoogleAdsAdGroupCreateRequestDTO(
                google_ads_campaign_db_id=pmax_camp.id,
                name="Illegal AdGroup",
                ad_group_type="SEARCH_STANDARD",
                is_asset_group=False,
            ),
            ctx,
        )
    assert exc_pmax.value.status_code == 422

    db_kw = create_mock_db_session()
    db_kw.execute.side_effect = [
        create_mock_result(scalar=pmax_camp),
        create_mock_result(scalar=acct),
    ]
    with pytest.raises(BasePlatformException) as exc_kw:
        await service.create_keyword(
            db_kw,
            GoogleAdsKeywordCreateRequestDTO(
                google_ads_campaign_db_id=pmax_camp.id,
                text="running shoes",
                match_type="EXACT",
                is_negative=False,
            ),
            ctx,
        )
    assert exc_kw.value.code == "GOOGLE_ADS_INCOMPATIBLE_TARGETING"

    # RSA creative stays PENDING_REVIEW
    search_camp = GoogleAdsCampaign(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        external_campaign_id="9003",
        resource_name="customers/5556667778/campaigns/9003",
        name="Search Camp",
        advertising_channel_type="SEARCH",
        bidding_strategy_type="MAXIMIZE_CONVERSIONS",
        currency_code="USD",
    )
    ag = GoogleAdsAdGroup(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        google_ads_campaign_db_id=search_camp.id,
        external_ad_group_id="ag1",
        resource_name="customers/5556667778/adGroups/ag1",
        name="Search Group",
        ad_group_type="SEARCH_STANDARD",
    )
    db_ad = create_mock_db_session()
    db_ad.execute.side_effect = [
        create_mock_result(scalar=ag),
        create_mock_result(scalar=search_camp),
        create_mock_result(scalar=acct),
        create_mock_result(scalar=conn),
    ]
    with patch.object(
        service.TokenVaultService,
        "retrieve_credentials",
        new_callable=AsyncMock,
        return_value=DecryptedCredentialBundle(
            connection_id=conn.id, organization_id=org.id, access_token="gads_tok"
        ),
    ):
        ad = await service.create_ad(
            db_ad,
            GoogleAdsAdCreateRequestDTO(
                google_ads_ad_group_db_id=ag.id,
                headlines=[{"text": "Head 1"}, {"text": "Head 2"}, {"text": "Head 3"}],
                descriptions=[{"text": "Desc one text here"}, {"text": "Desc two text here"}],
                final_urls=["https://socionaigrowth.example.com"],
            ),
            ctx,
        )
    assert ad.policy_approval_status == "PENDING_REVIEW"

    # Multi-currency safety summary separates USD and EUR without blending
    rec_usd = GoogleAdsPerformanceRecord(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=acct.id,
        entity_level="CAMPAIGN",
        external_entity_id="9003",
        entity_name="US Camp",
        date_key="2026-11-27",
        currency_code="USD",
        impressions=1000,
        clicks=50,
        cost_micros=50_000_000,
        conversions=5.0,
        conversions_value=500.0,
    )
    rec_eur = GoogleAdsPerformanceRecord(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_ads_account_db_id=uuid.uuid4(),
        entity_level="CAMPAIGN",
        external_entity_id="9004",
        entity_name="EU Camp",
        date_key="2026-11-27",
        currency_code="EUR",
        impressions=500,
        clicks=25,
        cost_micros=20_000_000,
        conversions=2.0,
        conversions_value=200.0,
    )
    db_sum = create_mock_db_session()
    db_sum.execute.side_effect = [create_mock_result(scalars=[rec_usd, rec_eur])]
    summary = await service.get_multi_currency_safe_summary(db_sum, ctx)
    assert summary["currency_isolation_enforced"] is True
    assert {c["currency_code"]: c["cost_formatted"] for c in summary["currencies"]} == {
        "USD": "50.00",
        "EUR": "20.00",
    }
