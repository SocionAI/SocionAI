export type CampaignStatus =
  | "DRAFT"
  | "PLANNED"
  | "PENDING_APPROVAL"
  | "APPROVED"
  | "SCHEDULED"
  | "ACTIVE"
  | "PAUSED"
  | "COMPLETED"
  | "CANCELLED"
  | "ARCHIVED"
  | "FAILED";

export type CampaignObjective =
  | "BRAND_AWARENESS"
  | "REACH"
  | "TRAFFIC"
  | "ENGAGEMENT"
  | "LEAD_GENERATION"
  | "CONVERSIONS"
  | "APP_PROMOTION"
  | "VIDEO_VIEWS"
  | "LOCAL_STORE_VISITS"
  | "PRODUCT_LAUNCH"
  | "EVENT_PROMOTION"
  | "CUSTOMER_RETENTION";

export type CampaignPriority = "LOW" | "MEDIUM" | "HIGH" | "URGENT";

export interface EmailVerificationSendResult {
  already_verified: boolean;
  challenge_id: string | null;
  expires_in_seconds: number;
  cooldown_seconds: number;
  delivery_status: string;
  masked_email: string;
}

export interface PasswordResetRequestResult {
  accepted: boolean;
  message: string;
}

export interface PasswordResetConfirmResult {
  reset: boolean;
  message: string;
}

export interface EmailDeliveryLogItem {
  id: string;
  organization_id: string | null;
  user_id: string | null;
  recipient_email: string;
  category: string;
  template_key: string;
  subject: string;
  provider_key: string;
  external_message_id: string;
  delivery_status: string;
  sanitized_error: string | null;
  sent_at: string | null;
  created_at: string | null;
}

export interface CampaignObjectiveDescriptor {
  code: CampaignObjective;
  label: string;
  description: string;
  recommended_channels: string[];
  primary_kpi: string;
}

export interface ChannelCapabilityDescriptor {
  provider_key: string;
  label: string;
  supported_modes: string[];
  capability_status: string;
  notes: string;
}

export interface CampaignChannelItem {
  id: string;
  campaign_id: string;
  provider_key: string;
  channel_type: string;
  publishing_mode: string;
  integration_connection_id: string | null;
  linked_google_ads_campaign_id: string | null;
  linked_whatsapp_campaign_id: string | null;
  external_account_id: string | null;
  external_account_name: string | null;
  capability_status: string;
  capability_notes: string | null;
  sync_status: string;
  config_json: Record<string, unknown>;
}

export interface CampaignAssetLinkItem {
  id: string;
  campaign_id: string;
  asset_kind: string;
  title: string;
  ai_content_id: string | null;
  ai_media_asset_id: string | null;
  publishing_media_asset_id: string | null;
  content_schedule_id: string | null;
  external_template_id: string | null;
  variant_label: string | null;
  sort_order: number;
  metadata_json: Record<string, unknown>;
}

export interface CampaignAudienceSegmentItem {
  id: string;
  organization_id: string;
  business_id: string | null;
  name: string;
  description: string | null;
  segment_type: string;
  filter_rules_json: Record<string, unknown>;
  consent_required: boolean;
  estimated_reach: number;
  opted_in_count: number;
  suppressed_count: number;
  synced_at: string | null;
  created_at: string;
}

export interface CampaignBudgetAllocationItem {
  id: string;
  provider_key: string;
  campaign_channel_id: string | null;
  planned_amount_cents: number;
  allocated_amount_cents: number;
  actual_spend_cents: number;
  daily_cap_cents: number | null;
}

export interface CampaignBudgetItem {
  id: string;
  campaign_id: string;
  currency: string;
  planned_budget_cents: number;
  approved_budget_cents: number;
  committed_spend_cents: number;
  actual_spend_cents: number;
  alert_threshold_pct: number;
  alert_80_triggered_at: string | null;
  alert_100_triggered_at: string | null;
  notes: string | null;
  utilization_pct: number;
  allocations: CampaignBudgetAllocationItem[];
}

export interface CampaignUtmItem {
  id: string;
  campaign_id: string;
  label: string;
  base_url: string;
  utm_source: string;
  utm_medium: string;
  utm_campaign: string;
  utm_term: string | null;
  utm_content: string | null;
  generated_url: string;
  click_target_provider: string | null;
  created_at: string;
}

export interface CampaignMetricSnapshotItem {
  id: string;
  campaign_id: string;
  provider_key: string;
  metric_date: string;
  impressions: number;
  reach: number;
  clicks: number;
  engagements: number;
  leads: number;
  conversions: number;
  video_views: number;
  spend_cents: number;
  revenue_cents: number;
  source_type: string;
}

export interface CampaignTaskItem {
  id: string;
  campaign_id: string;
  title: string;
  description: string | null;
  assignee_user_id: string | null;
  status: string;
  priority: string;
  due_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface CampaignCommentItem {
  id: string;
  campaign_id: string;
  author_user_id: string | null;
  parent_comment_id: string | null;
  body: string;
  is_internal: boolean;
  created_at: string;
}

export interface CampaignActivityItem {
  id: string;
  campaign_id: string;
  actor_user_id: string | null;
  activity_type: string;
  summary: string;
  details_json: Record<string, unknown>;
  occurred_at: string;
}

export interface CampaignStatusHistoryItem {
  id: string;
  campaign_id: string;
  actor_user_id: string | null;
  from_status: string | null;
  to_status: string;
  reason: string | null;
  created_at: string;
}

export interface CampaignSummary {
  id: string;
  organization_id: string;
  business_id: string;
  location_id: string | null;
  owner_user_id: string | null;
  code: string;
  name: string;
  objective: CampaignObjective;
  status: CampaignStatus;
  priority: CampaignPriority;
  start_at: string | null;
  end_at: string | null;
  timezone: string;
  approval_required: boolean;
  approval_status: string;
  planned_budget_cents: number;
  actual_spend_cents: number;
  currency: string;
  channels_count: number;
  channel_keys: string[];
  tags_json: string[];
  wizard_step: number;
  created_at: string;
  updated_at: string;
}

export interface CampaignDetail extends CampaignSummary {
  description: string | null;
  parent_campaign_id: string | null;
  active_approval_instance_id: string | null;
  target_kpi_json: Record<string, unknown>;
  wizard_payload_json: Record<string, unknown>;
  activated_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  archived_at: string | null;
  last_error_code: string | null;
  last_error_message: string | null;
  channels: CampaignChannelItem[];
  assets: CampaignAssetLinkItem[];
  audiences: CampaignAudienceSegmentItem[];
  budget: CampaignBudgetItem | null;
  utms: CampaignUtmItem[];
  metrics: CampaignMetricSnapshotItem[];
  history: CampaignStatusHistoryItem[];
  tasks: CampaignTaskItem[];
  comments: CampaignCommentItem[];
  activities: CampaignActivityItem[];
}

export interface CampaignDashboardOverview {
  total_campaigns: number;
  active_campaigns: number;
  scheduled_campaigns: number;
  pending_approval_campaigns: number;
  completed_campaigns: number;
  total_planned_budget_cents: number;
  total_actual_spend_cents: number;
  total_impressions: number;
  total_clicks: number;
  total_leads: number;
  total_conversions: number;
  total_revenue_cents: number;
  budget_utilization_pct: number;
  roas: number;
  status_breakdown: Record<string, number>;
  channel_breakdown: Record<string, number>;
}

export interface CampaignCalendarEventItem {
  id: string;
  event_kind: "CAMPAIGN_SPAN" | "SCHEDULED_POST" | string;
  campaign_id: string;
  campaign_name: string;
  title: string;
  status: string;
  starts_at: string | null;
  ends_at: string | null;
  channels: string[];
}

export interface CampaignAnalyticsSummary {
  total_impressions: number;
  total_reach: number;
  total_clicks: number;
  total_engagements: number;
  total_leads: number;
  total_conversions: number;
  total_spend_cents: number;
  total_revenue_cents: number;
  ctr_pct: number;
  cpc_cents: number;
  cpl_cents: number;
  roas: number;
  by_channel: Array<Record<string, string | number>>;
  by_campaign: Array<Record<string, string | number>>;
}
