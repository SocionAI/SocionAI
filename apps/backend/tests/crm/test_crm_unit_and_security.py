"""Comprehensive Unit, Integration, RBAC, Consent, Automation & Migration RLS Tests for Prompt 35 CRM."""

from __future__ import annotations

import base64
import io
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.common.events import EVENT_FIELDS, EVENT_TYPES
from app.core.authorization import Permission, PermissionDeniedException, role_has_permission
from app.core.exceptions import ValidationException
from app.main import app
from app.modules.ai_engine.ports import AiGenerationResponse
from app.modules.automation.actions import resolve_action_payload, validate_action
from app.modules.automation.schemas import ACTION_PERMISSIONS
from app.modules.crm import (
    analytics_service,
    comms_service,
    import_export,
    pipeline_service,
    scoring,
    segmentation_service,
    service,
    timeline_service,
)
from app.modules.crm.models import (
    CrmActivity,
    CrmContact,
    CrmLead,
    CrmOpportunity,
    CrmPipelineStage,
    CrmScoringRule,
    CrmSettings,
)
from app.modules.crm.schemas import (
    CrmCommunicationSendDTO,
    CrmContactMergeRequestDTO,
    CrmExportRequestDTO,
    CrmImportPreviewRequestDTO,
    CrmOpportunityMoveStageDTO,
)
from app.modules.crm.validators import normalize_email, normalize_phone_e164, redact_contact_pii
from app.modules.tenancy.models import MemberRole, MembershipStatus, OrganizationMembership
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def _ctx(
    role: str = MemberRole.OWNER.value,
    *,
    is_agency: bool = False,
    restricted_biz: list[str] | None = None,
):
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    membership = OrganizationMembership(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user.id,
        role=role,
        status=MembershipStatus.ACTIVE.value,
    )
    from app.core.tenancy import TenantContext

    return TenantContext(
        user=user,
        organization=org,
        membership=membership,
        role=role,
        is_agency_delegate=is_agency,
        restricted_business_ids=restricted_biz or [],
    )


def test_crm_rbac_and_pii_field_access() -> None:
    assert role_has_permission(MemberRole.OWNER.value, Permission.CRM_SETTINGS_MANAGE.value)
    assert role_has_permission(MemberRole.OWNER.value, Permission.CRM_CONTACTS_PII_VIEW.value)
    assert role_has_permission(MemberRole.MEMBER.value, Permission.CRM_LEADS_MANAGE.value)
    assert not role_has_permission(MemberRole.VIEWER.value, Permission.CRM_CONTACTS_PII_VIEW.value)
    assert not role_has_permission(MemberRole.VIEWER.value, Permission.CRM_EXPORT.value)
    assert not role_has_permission(
        MemberRole.COLLABORATOR.value, Permission.CRM_CONTACTS_PII_VIEW.value
    )

    masked = redact_contact_pii(
        {
            "full_name": "Alice Smith",
            "email": "alice@example.com",
            "secondary_emails_json": ["alt@example.com"],
            "phone_e164": "+15550109999",
            "secondary_phones_json": [],
            "address_line1": "123 Main St",
            "postal_code": "10001",
        },
        allow_pii=False,
    )
    assert masked["pii_redacted"] is True
    assert masked["email"] == "a***@example.com"
    assert masked["phone_e164"] == "+15****999"
    assert masked["address_line1"] == "[REDACTED]"


def test_alembic_migration_0026_enforces_rls_on_all_crm_tables() -> None:
    mig = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261202_0026_enterprise_crm_schema.py"
    )
    content = mig.read_text(encoding="utf-8")
    assert 'down_revision = "20261202_0025"' in content
    expected_tables = [
        "crm_settings",
        "crm_lifecycle_stages",
        "crm_tags",
        "crm_custom_field_definitions",
        "crm_companies",
        "crm_contacts",
        "crm_contact_tags",
        "crm_lead_sources",
        "crm_lead_assignment_rules",
        "crm_scoring_rules",
        "crm_leads",
        "crm_consent_records",
        "crm_pipelines",
        "crm_pipeline_stages",
        "crm_opportunities",
        "crm_opportunity_products",
        "crm_opportunity_stage_history",
        "crm_activities",
        "crm_segments",
        "crm_segment_membership_history",
        "crm_lifecycle_history",
        "crm_merge_history",
        "crm_communication_logs",
        "crm_import_jobs",
        "crm_export_jobs",
        "crm_audit_logs",
    ]
    for tbl in expected_tables:
        assert tbl in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content


def test_crm_automation_triggers_and_actions_contracts() -> None:
    for evt in (
        "crm.lead_qualified",
        "crm.lead_score_changed",
        "crm.contact_assigned",
        "crm.opportunity_created",
        "crm.opportunity_stage_changed",
        "crm.opportunity_won",
        "crm.opportunity_lost",
        "crm.customer_converted",
        "crm.customer_inactive",
        "crm.followup_overdue",
        "crm.segment_membership_changed",
    ):
        assert evt in EVENT_TYPES
    assert "lead_id" in EVENT_FIELDS
    assert "opportunity_id" in EVENT_FIELDS
    for act in (
        "crm_assign_lead",
        "crm_update_lead_status",
        "crm_update_contact_field",
        "crm_add_tag",
        "crm_remove_tag",
        "crm_create_task",
        "crm_create_reminder",
        "crm_add_to_campaign",
        "crm_update_lifecycle_stage",
    ):
        assert act in ACTION_PERMISSIONS

    dto = validate_action(
        "crm_assign_lead",
        {"lead_id": "$event.lead_id", "owner_user_id": str(uuid.uuid4())},
    )
    assert dto is not None
    resolved = resolve_action_payload(
        {"lead_id": "$event.lead_id", "owner_user_id": str(uuid.uuid4())},
        {"lead_id": str(uuid.uuid4())},
    )
    assert resolved["lead_id"] != "$event.lead_id"


def test_validators_and_xlsx_csv_tabular_parsing() -> None:
    assert normalize_email("  Alice@Example.COM ") == "alice@example.com"
    assert normalize_phone_e164("+1 (555) 010-1234") == "+15550101234"
    with pytest.raises(ValidationException):
        normalize_email("bad-email")

    csv_rows = import_export.parse_tabular_bytes(
        b"full_name,email\nBob Builder,bob@example.com\n", "CSV"
    )
    assert len(csv_rows) == 1
    assert csv_rows[0]["full_name"] == "Bob Builder"

    # Build minimal valid XLSX in memory
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "xl/sharedStrings.xml",
            '<?xml version="1.0"?><sst><si><t>full_name</t></si><si><t>email</t></si>'
            "<si><t>Carol Danvers</t></si><si><t>carol@example.com</t></si></sst>",
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            '<?xml version="1.0"?><worksheet><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2" t="s"><v>3</v></c></row>'
            "</sheetData></worksheet>",
        )
    xlsx_rows = import_export.parse_tabular_bytes(buf.getvalue(), "XLSX")
    assert len(xlsx_rows) == 1
    assert xlsx_rows[0]["email"] == "carol@example.com"


@pytest.mark.asyncio
async def test_lead_scoring_and_mocked_ai_assist_respect_human_review() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    settings_row = CrmSettings(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        qualified_score_threshold=50,
        high_priority_score_threshold=80,
    )
    rule = CrmScoringRule(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        name="Opted-in boost",
        rule_type="RULE",
        field_key="consent_status",
        operator="equals",
        expected_value="OPTED_IN",
        score_delta=25,
        priority=10,
    )
    db.execute = AsyncMock(side_effect=[create_mock_result(scalars=[rule])])
    lead = CrmLead(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Dana Scully",
        email="dana@example.com",
        phone_e164="+15550105555",
        company_name="X Corp",
        source_key="WEBSITE_FORM",
        consent_status="OPTED_IN",
        status="NEW",
    )
    score, breakdown = await scoring.compute_lead_score(
        db, lead=lead, settings_row=settings_row, engagement_events=2
    )
    assert score >= 55
    assert lead.status == "QUALIFIED"
    assert len(breakdown["factors"]) >= 3

    db2 = create_mock_db_session()
    with patch(
        "app.modules.crm.scoring.execute_text_with_failover",
        new=AsyncMock(
            return_value=(
                AiGenerationResponse(
                    text="Advisory analysis: verified email, phone, and opt-in consent.",
                    structured_json=None,
                    prompt_tokens=40,
                    completion_tokens=20,
                    total_tokens=60,
                    provider_key="sandbox",
                    model_key="sandbox-crm-v1",
                    is_sandbox=True,
                ),
                [],
            )
        ),
    ):
        await scoring.run_ai_lead_scoring(db2, ctx=ctx, lead=lead, settings_row=settings_row)
    assert lead.ai_score is not None
    assert lead.ai_explanation_json["requires_human_review"] is True
    assert lead.ai_explanation_json["is_prediction"] is True
    assert lead.status != "LOST"


@pytest.mark.asyncio
async def test_consent_blocks_opted_out_email_and_unapproved_whatsapp() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    opted_out_contact = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Opted Out User",
        email="out@example.com",
        phone_e164="+15550108888",
        consent_status="OPTED_OUT",
        do_not_contact=True,
    )
    db.get = AsyncMock(return_value=opted_out_contact)

    with pytest.raises(ValidationException, match="opted out"):
        await comms_service.send_crm_communication(
            db,
            ctx=ctx,
            dto=CrmCommunicationSendDTO(
                contact_id=opted_out_contact.id,
                channel="EMAIL",
                body="Promo message",
                human_approved=True,
            ),
        )

    # Unapproved human review also blocks
    with pytest.raises(ValidationException, match="Human approval"):
        await comms_service.send_crm_communication(
            db,
            ctx=ctx,
            dto=CrmCommunicationSendDTO(
                contact_id=opted_out_contact.id,
                channel="EMAIL",
                body="Promo message",
                human_approved=False,
            ),
        )

    # Opted-in WhatsApp still requires approved Meta template
    opted_in_contact = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Opted In User",
        phone_e164="+15550107777",
        consent_status="OPTED_IN",
        communication_preferences_json={"email": True, "whatsapp": True},
        do_not_contact=False,
    )
    db.get = AsyncMock(return_value=opted_in_contact)
    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    with pytest.raises(ValidationException, match="not approved"):
        await comms_service.send_crm_communication(
            db,
            ctx=ctx,
            dto=CrmCommunicationSendDTO(
                contact_id=opted_in_contact.id,
                channel="WHATSAPP",
                body="Hello",
                template_key="unapproved_tpl",
                human_approved=True,
            ),
        )


@pytest.mark.asyncio
async def test_duplicate_detection_and_contact_merge_with_audit() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    c1 = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Sam Carter",
        email="sam@example.com",
        phone_e164=None,
        tags_json=["vip"],
    )
    c2 = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Samantha Carter",
        email="sam@example.com",
        phone_e164="+15550102222",
        tags_json=["enterprise"],
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalars=[c1, c2]))
    dups = await service.detect_duplicate_contacts(db, ctx=ctx)
    assert len(dups) == 1
    assert dups[0].confidence == "HIGH"

    # Merge c2 into c1
    db2 = create_mock_db_session()
    db2.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=c1),
            create_mock_result(scalar=c2),
            create_mock_result(scalars=[]),
            create_mock_result(scalars=[]),
            create_mock_result(scalars=[]),
            create_mock_result(scalars=[]),
        ]
    )
    merged = await service.merge_contacts(
        db2,
        ctx=ctx,
        primary_contact_id=c1.id,
        dto=CrmContactMergeRequestDTO(duplicate_contact_id=c2.id, reason="Exact email duplicate"),
    )
    assert merged.phone_e164 == "+15550102222"
    assert sorted(merged.tags_json) == ["enterprise", "vip"]
    assert c2.merged_into_contact_id == c1.id
    assert c2.is_archived is True


@pytest.mark.asyncio
async def test_pipeline_stage_move_and_analytics_honest_limitations() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    pipe_id = uuid.uuid4()
    open_stage = CrmPipelineStage(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        pipeline_id=pipe_id,
        name="Proposal",
        stage_key="PROPOSAL",
        display_order=3,
        default_probability=50,
        stage_type="OPEN",
    )
    won_stage = CrmPipelineStage(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        pipeline_id=pipe_id,
        name="Closed Won",
        stage_key="CLOSED_WON",
        display_order=5,
        default_probability=100,
        stage_type="WON",
    )
    contact = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Deal Contact",
        lifecycle_stage_key="OPPORTUNITY",
        customer_status="PROSPECT",
    )
    opp = CrmOpportunity(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        pipeline_id=pipe_id,
        stage_id=open_stage.id,
        contact_id=contact.id,
        title="Enterprise License",
        amount_cents=500000,
        currency="USD",
        probability=50,
        status="OPEN",
        created_at=datetime.now(timezone.utc) - timedelta(days=5),
    )
    db.get = AsyncMock(side_effect=[opp, won_stage, contact])
    moved = await pipeline_service.move_opportunity_stage(
        db,
        ctx=ctx,
        opportunity_id=opp.id,
        dto=CrmOpportunityMoveStageDTO(
            stage_id=won_stage.id, win_loss_reason="Signed annual contract"
        ),
    )
    assert moved.status == "WON"
    assert moved.probability == 100
    assert contact.lifecycle_stage_key == "CUSTOMER"

    # CRM analytics computation
    db_an = create_mock_db_session()
    db_an.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[contact]),
            create_mock_result(scalars=[]),
            create_mock_result(scalars=[opp]),
        ]
    )
    analytics = await analytics_service.get_crm_analytics(db_an, ctx=ctx)
    assert analytics["total_contacts"] == 1
    assert analytics["won_revenue_cents"] == 500000
    assert analytics["customer_acquisition_cost_cents"] is None
    assert len(analytics["data_limitations"]) >= 1


@pytest.mark.asyncio
async def test_crm_api_routes_enforce_rbac_and_agency_isolation() -> None:
    viewer_ctx = _ctx(MemberRole.VIEWER.value)
    db = create_mock_db_session()

    with fastapi_dependency_overrides(
        app,
        viewer_ctx.user,
        viewer_ctx.organization,
        role=MemberRole.VIEWER.value,
        mock_db=db,
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/v1/crm/contacts", json={"full_name": "Unauthorized"})
            assert resp.status_code == 403
            resp_exp = await client.post(
                "/api/v1/crm/exports", json={"entity_type": "CONTACT", "export_format": "CSV"}
            )
            assert resp_exp.status_code == 403

    # Agency restricted business check
    allowed_biz = uuid.uuid4()
    forbidden_biz = uuid.uuid4()
    agency_ctx = _ctx(MemberRole.ADMIN.value, is_agency=True, restricted_biz=[str(allowed_biz)])
    assert agency_ctx.allows_business(allowed_biz) is True
    assert agency_ctx.allows_business(forbidden_biz) is False


@pytest.mark.asyncio
async def test_crm_export_pii_masking_and_expiry() -> None:
    # MEMBER may export, but holds no CRM_EXPORT_PII: the file must be masked.
    viewer_analyst = _ctx(MemberRole.MEMBER.value)
    assert viewer_analyst.has_permission(Permission.CRM_EXPORT.value)
    assert not viewer_analyst.has_permission(Permission.CRM_EXPORT_PII.value)
    db = create_mock_db_session()
    settings_row = CrmSettings(
        id=uuid.uuid4(), organization_id=viewer_analyst.organization.id, export_expiry_hours=24
    )
    ct = CrmContact(
        id=uuid.uuid4(),
        organization_id=viewer_analyst.organization.id,
        full_name="Secret Contact",
        email="secret@example.com",
        phone_e164="+15550103333",
        lifecycle_stage_key="LEAD",
        customer_status="PROSPECT",
    )
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=settings_row),
            create_mock_result(scalars=[ct]),
        ]
    )
    from app.core.entitlements import EntitlementDecision

    with patch(
        "app.modules.crm.service.check_entitlement",
        new=AsyncMock(
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED",
                message="ok",
                feature_key="crm.import_export.enabled",
            )
        ),
    ):
        job = await import_export.create_export_job(
            db,
            ctx=viewer_analyst,
            dto=CrmExportRequestDTO(entity_type="CONTACT", export_format="CSV"),
        )
    assert job.row_count == 1
    db.get = AsyncMock(return_value=job)
    _, content = await import_export.download_export_job(
        db, ctx=viewer_analyst, export_job_id=job.id
    )
    decoded = content.decode("utf-8")
    assert "secret@example.com" not in decoded
    assert "s***@example.com" in decoded


@pytest.mark.asyncio
async def test_crm_export_pii_allowed_only_with_explicit_egress_permission() -> None:
    """OWNER holds CRM_EXPORT_PII, so the same export keeps the contact's personal data."""
    owner = _ctx(MemberRole.OWNER.value)
    assert owner.has_permission(Permission.CRM_EXPORT_PII.value)
    db = create_mock_db_session()
    settings_row = CrmSettings(
        id=uuid.uuid4(), organization_id=owner.organization.id, export_expiry_hours=24
    )
    ct = CrmContact(
        id=uuid.uuid4(),
        organization_id=owner.organization.id,
        full_name="Named Contact",
        email="named@example.com",
        phone_e164="+15550104444",
        lifecycle_stage_key="LEAD",
        customer_status="PROSPECT",
    )
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=settings_row),
            create_mock_result(scalars=[ct]),
        ]
    )
    from app.core.entitlements import EntitlementDecision

    with patch(
        "app.modules.crm.service.check_entitlement",
        new=AsyncMock(
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED",
                message="ok",
                feature_key="crm.import_export.enabled",
            )
        ),
    ):
        job = await import_export.create_export_job(
            db,
            ctx=owner,
            dto=CrmExportRequestDTO(entity_type="CONTACT", export_format="CSV"),
        )
    db.get = AsyncMock(return_value=job)
    _, content = await import_export.download_export_job(db, ctx=owner, export_job_id=job.id)
    decoded = content.decode("utf-8")
    assert "named@example.com" in decoded


@pytest.mark.asyncio
async def test_crm_export_denied_without_export_permission() -> None:
    """A VIEWER holds neither CRM_EXPORT nor CRM_EXPORT_PII and is refused outright."""
    viewer = _ctx(MemberRole.VIEWER.value)
    assert not viewer.has_permission(Permission.CRM_EXPORT.value)
    with pytest.raises(PermissionDeniedException):
        await import_export.create_export_job(
            create_mock_db_session(),
            ctx=viewer,
            dto=CrmExportRequestDTO(entity_type="CONTACT", export_format="CSV"),
        )


@pytest.mark.asyncio
async def test_customer_timeline_and_segmentation_and_inbox_link_guards() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    contact = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Timeline Customer",
        email="timeline@example.com",
        country="US",
        lifecycle_stage_key="ACTIVE_CUSTOMER",
        customer_status="ACTIVE",
        consent_status="OPTED_IN",
        tags_json=["vip"],
        created_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    act = CrmActivity(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        contact_id=contact.id,
        activity_type="CALL",
        title="Discovery Call",
        status="COMPLETED",
        priority="HIGH",
        created_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db_tl = create_mock_db_session()
    db_tl.get = AsyncMock(return_value=contact)
    db_tl.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[act]),  # activities
            create_mock_result(scalars=[]),  # lifecycle
            create_mock_result(scalars=[]),  # leads
            create_mock_result(scalars=[]),  # opps
            create_mock_result(scalars=[]),  # comms
            create_mock_result(scalars=[]),  # audits
        ]
    )
    timeline = await timeline_service.get_customer_timeline(db_tl, ctx=ctx, contact_id=contact.id)
    assert len(timeline) >= 2
    assert any(item.title == "Discovery Call" for item in timeline)

    # Dynamic segmentation evaluation
    db_seg = create_mock_db_session()
    db_seg.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[contact]),
            create_mock_result(scalars=[]),
            create_mock_result(scalars=[]),
        ]
    )
    matched = await segmentation_service.evaluate_segment_contacts(
        db_seg,
        organization_id=ctx.organization.id,
        segment_mode="DYNAMIC",
        criteria={"country": "US", "tag": "vip"},
        static_contact_ids=[],
    )
    assert len(matched) == 1
    assert matched[0].id == contact.id

    # Inbox link requires confirmed_match=True when linking an existing contact
    conv = SimpleNamespace(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        is_deleted=False,
        primary_contact_id=uuid.uuid4(),
        business_id=None,
        location_id=None,
        platform="facebook",
    )
    inbox_ct = SimpleNamespace(
        id=conv.primary_contact_id,
        display_name="Timeline Customer",
        email="timeline@example.com",
        phone_e164=None,
        whatsapp_contact_id=None,
    )
    db_inb = create_mock_db_session()
    db_inb.get = AsyncMock(side_effect=[conv, inbox_ct])
    with fastapi_dependency_overrides(
        app,
        ctx.user,
        ctx.organization,
        role=MemberRole.OWNER.value,
        mock_db=db_inb,
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/crm/inbox/link",
                json={
                    "conversation_id": str(conv.id),
                    "contact_id": str(contact.id),
                    "confirmed_match": False,
                },
            )
            assert resp.status_code == 422


@pytest.mark.asyncio
async def test_import_preview_and_execute_with_duplicate_skip() -> None:
    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    settings_row = CrmSettings(
        id=uuid.uuid4(), organization_id=ctx.organization.id, import_max_rows=500
    )
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=settings_row),
            create_mock_result(scalars=["existing@example.com"]),
            create_mock_result(scalars=[]),
        ]
    )
    csv_b64 = base64.b64encode(
        b"full_name,email,phone_e164\nExisting Person,existing@example.com,+15550101111\nNew Person,new@example.com,+15550102222\n"
    ).decode("ascii")
    from app.core.entitlements import EntitlementDecision

    with patch(
        "app.modules.crm.service.check_entitlement",
        new=AsyncMock(
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED",
                message="ok",
                feature_key="crm.import_export.enabled",
            )
        ),
    ):
        job = await import_export.preview_import(
            db,
            ctx=ctx,
            dto=CrmImportPreviewRequestDTO(
                entity_type="CONTACT",
                filename="contacts.csv",
                file_format="CSV",
                content_base64=csv_b64,
                duplicate_policy="SKIP",
            ),
        )
    assert job.total_rows == 2
    assert job.valid_rows == 2
    assert job.duplicate_count == 1


@pytest.mark.asyncio
async def test_crm_automation_execute_action_and_idempotency() -> None:
    from app.modules.automation.actions import execute_action

    ctx = _ctx(MemberRole.OWNER.value)
    biz_id = uuid.uuid4()
    op_id = uuid.uuid4()
    lead = CrmLead(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Automation Lead",
        status="NEW",
    )
    contact = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="Automation Contact",
        lifecycle_stage_key="LEAD",
        customer_status="PROSPECT",
        tags_json=[],
    )

    db_assign = create_mock_db_session()
    db_assign.get = AsyncMock(return_value=lead)
    with (
        patch(
            "app.modules.business.services.get_business",
            new=AsyncMock(return_value=SimpleNamespace(id=biz_id)),
        ),
        patch(
            "app.modules.business.services.authorize_business_access",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.modules.crm.automation_hooks.domain_effect_recorded",
            new=AsyncMock(return_value=False),
        ),
    ):
        res1 = await execute_action(
            db_assign,
            action="crm_assign_lead",
            payload={"lead_id": str(lead.id), "owner_user_id": str(ctx.user.id)},
            business_id=biz_id,
            tenant_context=ctx,
            operation_id=op_id,
        )
    assert res1["owner_user_id"] == str(ctx.user.id)
    assert lead.owner_user_id == ctx.user.id

    # Idempotent replay skips double mutation
    with (
        patch(
            "app.modules.business.services.get_business",
            new=AsyncMock(return_value=SimpleNamespace(id=biz_id)),
        ),
        patch(
            "app.modules.business.services.authorize_business_access",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.modules.crm.automation_hooks.domain_effect_recorded",
            new=AsyncMock(return_value=True),
        ),
    ):
        res_replay = await execute_action(
            db_assign,
            action="crm_assign_lead",
            payload={"lead_id": str(lead.id), "owner_user_id": str(ctx.user.id)},
            business_id=biz_id,
            tenant_context=ctx,
            operation_id=op_id,
        )
    assert res_replay["idempotent_replay"] is True

    # Lifecycle stage update via execute_action
    db_life = create_mock_db_session()
    db_life.get = AsyncMock(return_value=contact)
    with (
        patch(
            "app.modules.business.services.get_business",
            new=AsyncMock(return_value=SimpleNamespace(id=biz_id)),
        ),
        patch(
            "app.modules.business.services.authorize_business_access",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.modules.crm.automation_hooks.domain_effect_recorded",
            new=AsyncMock(return_value=False),
        ),
    ):
        res_life = await execute_action(
            db_life,
            action="crm_update_lifecycle_stage",
            payload={"contact_id": str(contact.id), "lifecycle_stage_key": "CUSTOMER"},
            business_id=biz_id,
            tenant_context=ctx,
            operation_id=uuid.uuid4(),
        )
    assert res_life["lifecycle_stage_key"] == "CUSTOMER"
    assert contact.lifecycle_stage_key == "CUSTOMER"


@pytest.mark.asyncio
async def test_crm_overdue_sweep_and_ai_assist_finops() -> None:
    from app.modules.crm import ai_assist
    from app.modules.crm.schemas import CrmAiAssistRequestDTO

    ctx = _ctx(MemberRole.OWNER.value)
    db = create_mock_db_session()
    overdue_act = CrmActivity(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        assigned_user_id=ctx.user.id,
        activity_type="TASK",
        title="Overdue follow-up",
        status="OPEN",
        due_at=datetime.now(timezone.utc) - timedelta(hours=3),
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalars=[overdue_act]))
    with patch(
        "app.modules.crm.timeline_service.emit_publishing_notification", new=AsyncMock()
    ) as notify_mock:
        cnt = await timeline_service.notify_overdue_activities_for_org(
            db, organization_id=ctx.organization.id
        )
    assert cnt == 1
    assert overdue_act.overdue_notified_at is not None
    notify_mock.assert_awaited_once()

    # AI assist records usage and always marks requires_human_review=True
    db_ai = create_mock_db_session()
    lead = CrmLead(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        full_name="AI Prospect",
        source_key="WEBSITE_FORM",
        status="QUALIFIED",
        lead_score=78,
        consent_status="OPTED_IN",
    )
    db_ai.get = AsyncMock(return_value=lead)
    settings_row = CrmSettings(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        ai_capabilities_json={"draft_email": True, "lead_qualification": True},
    )
    with (
        patch(
            "app.modules.crm.ai_assist.ensure_crm_entitlement",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.modules.crm.ai_assist.get_or_create_crm_settings",
            new=AsyncMock(return_value=settings_row),
        ),
        patch(
            "app.modules.crm.ai_assist.execute_text_with_failover",
            new=AsyncMock(
                return_value=(
                    AiGenerationResponse(
                        provider_key="gemini",
                        model_key="gemini-2.5-flash",
                        text="Draft follow-up email based on qualified inquiry.",
                        structured_json=None,
                        prompt_tokens=45,
                        completion_tokens=20,
                        total_tokens=65,
                        is_sandbox=True,
                    ),
                    [],
                )
            ),
        ),
    ):
        ai_res = await ai_assist.generate_crm_ai_assistance(
            db_ai,
            ctx=ctx,
            dto=CrmAiAssistRequestDTO(capability="draft_email", lead_id=lead.id),
        )
    assert ai_res.requires_human_review is True
    assert ai_res.is_prediction is True
    assert ai_res.prompt_tokens == 45
    assert db_ai.add.call_count >= 1


@pytest.mark.asyncio
async def test_crm_admin_overview_route_auth_and_non_pii() -> None:
    from app.core.authorization import PlatformAdminRole

    admin_user = create_mock_user(email="crm.admin@socionai.example.com")
    admin_user.is_platform_admin = True
    admin_user.platform_role = PlatformAdminRole.SUPER_ADMIN.value
    org = create_mock_organization(name="Admin Governance Org")
    db = create_mock_db_session()
    db.info = {}
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[org.id]),
            create_mock_result(),  # bind_organization_context
            create_mock_result(scalar=1),  # CrmSettings count
            create_mock_result(scalar=25),  # total_contacts
            create_mock_result(all_items=[("NEW", 4), ("QUALIFIED", 5), ("CONVERTED", 2)]),
            create_mock_result(all_items=[("OPEN", 3), ("WON", 2)]),
            create_mock_result(scalar=1),  # active_pipelines
            create_mock_result(scalar=3),  # active_segments
            create_mock_result(scalar=2),  # import_jobs_total
            create_mock_result(scalar=1),  # export_jobs_total
            create_mock_result(),  # reset config
        ]
    )

    with fastapi_dependency_overrides(
        app, user=admin_user, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/v1/crm/admin/overview")
            assert resp.status_code == 200
            body = resp.json()["data"]
            assert body["organizations_total"] == 1
            assert body["crm_enabled_organizations"] == 1
            assert body["total_contacts"] == 25
            assert body["total_leads"] == 11
            assert body["qualified_leads"] == 5
            assert body["converted_leads"] == 2
            assert body["won_opportunities"] == 2
            assert "email" not in body
            assert "phone_e164" not in body

    non_admin = create_mock_user(email="viewer@socionai.example.com")
    non_admin.is_platform_admin = False
    with fastapi_dependency_overrides(
        app, user=non_admin, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp_denied = await client.get("/api/v1/crm/admin/overview")
            assert resp_denied.status_code == 403


@pytest.mark.asyncio
async def test_crm_list_endpoints_pagination_and_sorting_real_services() -> None:
    user = create_mock_user(email="crm.list@socionai.example.com")
    user.is_platform_admin = False
    org = create_mock_organization(name="CRM Pagination Org")
    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=0),
            create_mock_result(scalars=[]),
        ]
        * 6
    )

    with fastapi_dependency_overrides(
        app, user=user, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for endpoint, sort_col in (
                ("/api/v1/crm/companies", "name"),
                ("/api/v1/crm/contacts", "full_name"),
                ("/api/v1/crm/leads", "lead_score"),
                ("/api/v1/crm/opportunities", "amount_cents"),
                ("/api/v1/crm/segments", "member_count"),
                ("/api/v1/crm/activities", "due_at"),
            ):
                resp = await client.get(
                    f"{endpoint}?page=1&page_size=10&sort_by={sort_col}&sort_order=asc"
                )
                assert resp.status_code == 200, f"{endpoint}: {resp.text}"
                body = resp.json()
                assert body["data"] == []
                assert body["meta"]["sort_by"] == sort_col
                assert body["meta"]["sort_order"] == "asc"


@pytest.mark.asyncio
async def test_ensure_crm_entitlement_uses_real_decision_fields() -> None:
    from app.core.entitlements import EntitlementDecision, EntitlementDeniedException
    from app.modules.crm import service as crm_service

    db = create_mock_db_session()
    org_id = uuid.uuid4()
    with patch(
        "app.modules.crm.service.check_entitlement",
        new=AsyncMock(
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED",
                message="OK",
                feature_key="crm.enabled",
            )
        ),
    ):
        await crm_service.ensure_crm_entitlement(db, org_id, "crm.enabled")

    with (
        patch(
            "app.modules.crm.service.check_entitlement",
            new=AsyncMock(
                return_value=EntitlementDecision(
                    is_allowed=False,
                    code="FEATURE_NOT_IN_PLAN",
                    message="CRM is not enabled on this plan.",
                    feature_key="crm.enabled",
                )
            ),
        ),
        pytest.raises(EntitlementDeniedException) as exc_info,
    ):
        await crm_service.ensure_crm_entitlement(db, org_id, "crm.enabled")
    assert exc_info.value.code == "FEATURE_NOT_IN_PLAN"
    assert exc_info.value.status_code == 403
