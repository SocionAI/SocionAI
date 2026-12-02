export type MetricAvailabilityStatus =
  | "AVAILABLE"
  | "ACTUAL_ZERO"
  | "NOT_CONNECTED"
  | "PERMISSION_UNAVAILABLE"
  | "NOT_SYNCHRONIZED"
  | "UNSUPPORTED_BY_PROVIDER"
  | "SYNC_FAILED";

export interface FreshnessInfoDTO {
  provider_key: string;
  display_name: string;
  connection_status: string;
  availability_status: MetricAvailabilityStatus;
  last_synced_at?: string | null;
  freshness_lag_seconds?: number | null;
  last_error?: string | null;
  unsupported_notes?: string | null;
}

export interface MetricCardDTO {
  metric_key: string;
  display_name: string;
  category: string;
  unit: string;
  value?: number | null;
  previous_value?: number | null;
  change_percent?: number | null;
  currency_code?: string | null;
  availability_status: MetricAvailabilityStatus;
  status_reason?: string | null;
  supported_providers: string[];
}

export interface TimeSeriesPointDTO {
  date_key: string;
  label: string;
  metrics: Record<string, number | null | undefined>;
  previous_metrics: Record<string, number | null | undefined>;
}

export interface PlatformBreakdownDTO {
  provider_key: string;
  display_name: string;
  availability_status: MetricAvailabilityStatus;
  connection_count: number;
  impressions?: number | null;
  reach?: number | null;
  engagement?: number | null;
  followers?: number | null;
  clicks?: number | null;
  conversions?: number | null;
  spend?: number | null;
  currency_code?: string | null;
  last_synced_at?: string | null;
}

export interface UnifiedDashboardResponse {
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  preset: string;
  timezone_name: string;
  start_date: string;
  end_date: string;
  prev_start_date: string;
  prev_end_date: string;
  currency_code?: string | null;
  mixed_currencies_detected: boolean;
  ai_insights_enabled: boolean;
  cards: MetricCardDTO[];
  time_series: TimeSeriesPointDTO[];
  platform_breakdown: PlatformBreakdownDTO[];
  freshness: FreshnessInfoDTO[];
  publishing_summary: Record<string, unknown>;
  review_summary: Record<string, unknown>;
  campaign_summary: Record<string, unknown>;
}

export interface PlatformReportResponse {
  provider_key: string;
  display_name: string;
  preset: string;
  timezone_name: string;
  start_date: string;
  end_date: string;
  availability_status: MetricAvailabilityStatus;
  status_reason?: string | null;
  supported_metrics: string[];
  unsupported_notes?: string | null;
  freshness: FreshnessInfoDTO;
  cards: MetricCardDTO[];
  time_series: TimeSeriesPointDTO[];
  breakdown_rows: Array<Record<string, unknown>>;
  top_items: Array<Record<string, unknown>>;
}

export interface CampaignAnalyticsItemDTO {
  campaign_id: string;
  name: string;
  status: string;
  objective?: string | null;
  currency_code?: string | null;
  budget_amount?: number | null;
  actual_spend?: number | null;
  budget_utilization_pct?: number | null;
  impressions?: number | null;
  reach?: number | null;
  clicks?: number | null;
  engagements?: number | null;
  leads?: number | null;
  conversions?: number | null;
  revenue?: number | null;
  roi_percent?: number | null;
  cpl?: number | null;
  channel_breakdown: Array<Record<string, unknown>>;
  utm_breakdown: Array<Record<string, unknown>>;
}

export interface CampaignAnalyticsResponse {
  preset: string;
  timezone_name: string;
  start_date: string;
  end_date: string;
  currency_code?: string | null;
  mixed_currencies_detected: boolean;
  summary_cards: MetricCardDTO[];
  items: CampaignAnalyticsItemDTO[];
  total: number;
}

export interface ContentPerformanceItemDTO {
  post_id: string;
  title: string;
  content_type: string;
  status: string;
  platforms: string[];
  published_at?: string | null;
  impressions?: number | null;
  engagement?: number | null;
  engagement_rate?: number | null;
  clicks?: number | null;
  views?: number | null;
  is_reuse_candidate: boolean;
  availability_status: MetricAvailabilityStatus;
}

export interface ContentPerformanceResponse {
  preset: string;
  timezone_name: string;
  start_date: string;
  end_date: string;
  total_posts: number;
  published_posts: number;
  scheduled_posts: number;
  approved_posts: number;
  top_performing: ContentPerformanceItemDTO[];
  lowest_performing: ContentPerformanceItemDTO[];
  reuse_candidates: ContentPerformanceItemDTO[];
  by_content_type: Array<Record<string, unknown>>;
  by_platform: Array<Record<string, unknown>>;
  by_publish_hour: Array<Record<string, unknown>>;
  consistency_series: Array<Record<string, unknown>>;
}

export interface AgencyClientPerformanceDTO {
  business_id: string;
  business_name: string;
  relationship_type: string;
  connected_platforms: string[];
  impressions?: number | null;
  engagement?: number | null;
  clicks?: number | null;
  leads?: number | null;
  conversions?: number | null;
  spend?: number | null;
  currency_code?: string | null;
}

export interface MultiLocationComparisonDTO {
  location_id: string;
  business_id: string;
  location_name: string;
  city?: string | null;
  impressions?: number | null;
  website_clicks?: number | null;
  calls?: number | null;
  direction_requests?: number | null;
  reviews_count: number;
  average_rating?: number | null;
  availability_status: MetricAvailabilityStatus;
}

export interface AgencyMultiLocationResponse {
  preset: string;
  timezone_name: string;
  start_date: string;
  end_date: string;
  organization_summary: Record<string, unknown>;
  clients: AgencyClientPerformanceDTO[];
  locations: MultiLocationComparisonDTO[];
}

export interface ReportTemplateDTO {
  template_key: string;
  name: string;
  category: string;
  description?: string | null;
  default_config_json: Record<string, unknown>;
  is_system: boolean;
}

export interface ReportDefinitionDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  template_key?: string | null;
  name: string;
  description?: string | null;
  config_json: Record<string, unknown>;
  created_by_user_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReportExecutionDTO {
  id: string;
  report_definition_id: string;
  scheduled_report_id?: string | null;
  export_format: string;
  status: string;
  filename: string;
  file_size_bytes: number;
  row_count: number;
  checksum_sha256?: string | null;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface ScheduledReportDTO {
  id: string;
  organization_id: string;
  report_definition_id: string;
  name: string;
  frequency: string;
  cron_expression?: string | null;
  timezone_name: string;
  export_format: string;
  is_active: boolean;
  next_run_at?: string | null;
  last_run_at?: string | null;
  last_status?: string | null;
  recipients: Array<{
    id: string;
    recipient_type: string;
    email: string;
    is_verified: boolean;
    is_active: boolean;
  }>;
  created_at: string;
}

export interface AiInsightDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  provider_key?: string | null;
  period_start: string;
  period_end: string;
  summary_text: string;
  observations_json: Array<Record<string, unknown>>;
  recommendations_json: Array<Record<string, unknown>>;
  supporting_metrics_json: Record<string, unknown>;
  ai_provider_key: string;
  model_key: string;
  prompt_tokens: number;
  completion_tokens: number;
  is_sandbox: boolean;
  created_at: string;
}

export interface AnalyticsSettingsDTO {
  organization_id: string;
  ai_insights_enabled: boolean;
  default_timezone: string;
  default_currency: string;
  updated_at: string;
}

export interface AdminPlatformBiResponse {
  generated_at: string;
  period_start: string;
  period_end: string;
  registered_organizations: number;
  active_tenants: number;
  active_subscriptions: number;
  connected_social_accounts: number;
  connected_accounts_by_platform: Array<{ provider_key: string; count: number }>;
  integration_health_summary: Array<{ health_status: string; count: number }>;
  analytics_sync_activity: {
    total_runs: number;
    succeeded: number;
    failed: number;
    records_processed: number;
  };
  report_generation_activity: {
    total_exports: number;
    by_format: Record<string, number>;
    report_storage_bytes: number;
  };
  ai_usage_summary: {
    total_requests: number;
    sandbox_requests: number;
    total_tokens: number;
  };
  storage_consumption_bytes: number;
  recent_sync_runs: Array<Record<string, unknown>>;
}
