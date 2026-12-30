"""
Ecosystem, Low-Code, Voice AI, Search & Deeper Sub-Models (Phase 8A).
Tenant-scoped tables include organization_id + tenant_id and PostgreSQL RLS.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PluginMarketplaceItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "plugin_marketplace_items"

    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(
        String(64), default="INTEGRATION", index=True, nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    manifest_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SdkDistributionSpec(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "sdk_distribution_specs"

    sdk_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    language: Mapped[str] = mapped_column(String(48), nullable=False)
    package_name: Mapped[str] = mapped_column(String(160), nullable=False)
    latest_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    docs_url: Mapped[str] = mapped_column(String(300), nullable=False)


class ReferenceCountry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reference_countries"

    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ReferenceCurrency(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reference_currencies"

    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    symbol: Mapped[str] = mapped_column(String(12), default="$", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ReferenceLanguage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reference_languages"

    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TenantPluginInstallation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_plugin_installations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    plugin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("plugin_marketplace_items.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="INSTALLED", nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class PluginReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "plugin_reviews"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    plugin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("plugin_marketplace_items.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)


class DeveloperApp(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "developer_apps"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    client_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    client_secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    redirect_uris: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    scopes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class LowCodeComponent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "low_code_components"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    component_type: Mapped[str] = mapped_column(String(48), default="FORM", nullable=False)
    schema_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class VisualWorkflowDefinition(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "visual_workflow_definitions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(64), default="WEBHOOK", nullable=False)
    nodes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    edges_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class VisualWorkflowExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "visual_workflow_executions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("visual_workflow_definitions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    input_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class VoiceAiInteraction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "voice_ai_interactions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    ivr_queue_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ivr_queue_configs.id", ondelete="SET NULL"), nullable=True
    )
    caller_number_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    recording_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_evidence_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    transcript: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sentiment: Mapped[str] = mapped_column(String(32), default="UNKNOWN", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)


class EnterpriseSearchDocumentIndex(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "enterprise_search_documents"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class SavedSearch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "saved_searches"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    query_text: Mapped[str] = mapped_column(String(240), nullable=False)
    filters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class EnterpriseCollaborationTeam(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "enterprise_collaboration_teams"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(300), default="", nullable=False)


class EnterpriseCollaborationMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "enterprise_collaboration_messages"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    team_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("enterprise_collaboration_teams.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)


class CrmLeadRoutingRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "crm_lead_routing_rules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    criteria_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    assign_to_role: Mapped[str] = mapped_column(String(64), default="SALES_REP", nullable=False)
    priority_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CrmLeadScoringRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "crm_lead_scoring_rules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    signal_key: Mapped[str] = mapped_column(String(80), nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CrmLeadCaptureForm(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "crm_lead_capture_forms"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    fields_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CustomerQuotation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_quotations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    quote_number: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    total_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)


class CustomerInvoice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_invoices"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    amount_due_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)


class BookingWidgetConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "booking_widget_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    widget_name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    theme_color: Mapped[str] = mapped_column(String(24), default="#E32200", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CalendarSyncConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "calendar_sync_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(48), default="GOOGLE_CALENDAR", nullable=False)
    calendar_id: Mapped[str] = mapped_column(String(180), nullable=False)
    sync_direction: Mapped[str] = mapped_column(String(24), default="BIDIRECTIONAL", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CallQueueConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "call_queue_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    queue_name: Mapped[str] = mapped_column(String(120), nullable=False)
    max_wait_seconds: Mapped[int] = mapped_column(Integer, default=180, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CallbackSchedule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "callback_schedules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    customer_phone_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False)


class TaxRate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tax_rates"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    region_code: Mapped[str] = mapped_column(String(24), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    rate_bps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Refund(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "billing_refunds"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customer_invoices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    amount_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="REQUESTED", nullable=False)


class LowCodeExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "low_code_executions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    component_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("low_code_components.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    input_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class DeveloperWebhook(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "developer_webhooks"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    app_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("developer_apps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_url: Mapped[str] = mapped_column(String(400), nullable=False)
    events: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DocumentIntelligenceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "document_intelligence_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    document_name: Mapped[str] = mapped_column(String(200), nullable=False)
    doc_category: Mapped[str] = mapped_column(String(64), default="CONTRACT", nullable=False)
    extracted_fields_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    confidence_score: Mapped[int] = mapped_column(Integer, default=95, nullable=False)


class CustomerSuccessPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_success_plans"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    plan_title: Mapped[str] = mapped_column(String(160), nullable=False)
    milestones_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class CustomerRenewalUpsell(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_renewal_upsells"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    opportunity_type: Mapped[str] = mapped_column(String(32), default="RENEWAL", nullable=False)
    estimated_arr_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)


class CrmDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "crm_documents"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_url: Mapped[str] = mapped_column(String(400), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(48), default="PROPOSAL", nullable=False)


class MeetingIntegrationConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "meeting_integration_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(48), default="ZOOM", nullable=False)
    account_email: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class InboxProviderConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "inbox_provider_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(48), default="IMAP_SMTP", nullable=False)
    channel_address: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ConversationMergeLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "conversation_merge_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    source_thread_id: Mapped[str] = mapped_column(String(120), nullable=False)
    target_thread_id: Mapped[str] = mapped_column(String(120), nullable=False)
    merged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class EnterpriseLicense(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "enterprise_licenses"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    license_key_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    seat_limit: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class LicenseActivation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "license_activations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    license_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("enterprise_licenses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    activated_node: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVATED", nullable=False)


class TaxRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tax_rules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TaxExemption(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tax_exemptions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    certificate_ref: Mapped[str] = mapped_column(String(120), nullable=False)
    region_code: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)


class SavedPaymentMethod(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "saved_payment_methods"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    brand: Mapped[str] = mapped_column(String(32), default="VISA", nullable=False)
    last4: Mapped[str] = mapped_column(String(4), nullable=False)
    exp_month: Mapped[int] = mapped_column(Integer, nullable=False)
    exp_year: Mapped[int] = mapped_column(Integer, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PaymentGatewayConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "payment_gateway_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(48), default="STRIPE", nullable=False)
    mode: Mapped[str] = mapped_column(String(24), default="SANDBOX", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RegistrationConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "registration_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    allow_self_signup: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_email_otp: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_captcha: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class UpgradeRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "upgrade_requests"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    requested_tier: Mapped[str] = mapped_column(String(48), nullable=False)
    notes: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)


class ReferenceState(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reference_states"

    country_code: Mapped[str] = mapped_column(String(8), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class ReferenceCity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reference_cities"

    country_code: Mapped[str] = mapped_column(String(8), index=True, nullable=False)
    state_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class IotDeviceTelemetry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "iot_device_telemetry"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    device_id: Mapped[str] = mapped_column(String(120), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False)
    metric_value: Mapped[str] = mapped_column(String(120), nullable=False)


class BlockchainAuditRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "blockchain_audit_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    chain_anchor_ref: Mapped[str] = mapped_column(String(160), nullable=False)


class DigitalTwinSimulation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "digital_twin_simulations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(160), nullable=False)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    outcome_summary: Mapped[str] = mapped_column(String(400), default="SIMULATED", nullable=False)
