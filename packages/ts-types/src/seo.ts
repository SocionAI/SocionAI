export type SeoVerificationMethod = "DNS_TXT" | "HTML_FILE" | "META_TAG";
export type SeoVerificationStatus = "PENDING" | "VERIFIED" | "FAILED" | "EXPIRED";
export type SeoMetricProvenance = "MEASURED" | "ESTIMATED" | "UNAVAILABLE";

export interface SeoSettingsDTO {
  id: string;
  organization_id: string;
  default_max_crawl_pages: number;
  default_max_crawl_depth: number;
  default_crawl_rate_rps: string | number;
  default_request_timeout_seconds: number;
  default_max_response_bytes: number;
  respect_robots_txt: boolean;
  ai_optimization_enabled: boolean;
  recommendation_min_severity: string;
  keyword_tracking_provider: string;
  backlink_provider_key: string;
  data_retention_days: number;
  usage_limits_json: Record<string, unknown>;
  audit_config_json: Record<string, unknown>;
  updated_at?: string | null;
}

export interface SeoWebsiteDTO {
  id: string;
  organization_id: string;
  project_id?: string | null;
  business_id: string;
  location_id?: string | null;
  name: string;
  website_url: string;
  normalized_url: string;
  primary_domain: string;
  preferred_domain_mode: string;
  verification_status: SeoVerificationStatus | string;
  gsc_connection_id?: string | null;
  gsc_site_url?: string | null;
  ga4_property_db_id?: string | null;
  sitemap_url?: string | null;
  robots_txt_url?: string | null;
  last_audit_at?: string | null;
  latest_health_score?: number | null;
  is_active: boolean;
  linked_location_ids: string[];
  created_at: string;
}

export interface SeoDomainDTO {
  id: string;
  organization_id: string;
  website_id: string;
  domain_name: string;
  is_primary: boolean;
  preferred_host?: string | null;
  verification_status: string;
  verified_method?: string | null;
  verified_at?: string | null;
  created_at: string;
}

export interface SeoDomainVerificationDTO {
  id: string;
  domain_id: string;
  method: SeoVerificationMethod | string;
  challenge_token: string;
  expected_record_target: string;
  expected_record_value: string;
  status: string;
  attempt_count: number;
  last_checked_at?: string | null;
  verified_at?: string | null;
  failure_reason?: string | null;
}

export interface SeoKeywordGroupDTO {
  id: string;
  website_id: string;
  name: string;
  description?: string | null;
  intent_category: string;
  created_at: string;
}

export interface SeoKeywordDTO {
  id: string;
  website_id: string;
  keyword_group_id?: string | null;
  location_id?: string | null;
  keyword_text: string;
  intent_category: string;
  status: string;
  target_url?: string | null;
  country_code: string;
  device_type: string;
  language_code: string;
  tags_json: string[];
  latest_clicks?: number | null;
  latest_impressions?: number | null;
  latest_ctr?: string | number | null;
  latest_avg_position?: string | number | null;
  latest_search_volume?: number | null;
  latest_difficulty?: string | number | null;
  volume_provenance: SeoMetricProvenance | string;
  position_provenance: SeoMetricProvenance | string;
  data_source: string;
  last_observed_at?: string | null;
  created_at: string;
}

export interface SeoAuditJobDTO {
  id: string;
  website_id: string;
  schedule_id?: string | null;
  trigger_type: string;
  status: string;
  seed_url: string;
  max_pages: number;
  max_depth: number;
  respect_robots_txt: boolean;
  pages_crawled: number;
  pages_skipped: number;
  issues_detected: number;
  critical_issues: number;
  overall_health_score?: number | null;
  started_at?: string | null;
  completed_at?: string | null;
  sanitized_error?: string | null;
  created_at: string;
}

export interface SeoAuditDetailDTO {
  job: SeoAuditJobDTO;
  result: {
    score_disclaimer: string;
    overall_score: number;
    technical_score: number;
    on_page_score: number;
    structured_data_score: number;
    accessibility_ux_score: number;
    robots_txt_present: boolean;
    sitemap_present: boolean;
    https_enforced: boolean;
    summary_json: Record<string, unknown>;
  } | null;
  issues: Array<{
    id: string;
    category: string;
    severity: string;
    rule_code: string;
    title: string;
    description: string;
    affected_url: string;
    recommended_fix: string;
  }>;
  pages: Array<{
    id: string;
    page_url: string;
    canonical_url?: string | null;
    status_code: number;
    response_time_ms: number;
    title?: string | null;
    meta_description?: string | null;
    h1_count: number;
    word_count: number;
    images_missing_alt: number;
    structured_data_types_json: string[];
    open_graph_json: Record<string, string>;
    twitter_card_json: Record<string, string>;
  }>;
  logs: Array<{
    id: string;
    level: string;
    event_code: string;
    target_url?: string | null;
    message: string;
    created_at: string;
  }>;
  historical_comparison?: {
    previous_audit_job_id: string;
    previous_overall_score: number;
    score_delta: number;
  } | null;
}

export interface SeoRecommendationDTO {
  id: string;
  website_id?: string | null;
  business_id?: string | null;
  source: string;
  affected_resource: string;
  title: string;
  description: string;
  priority: string;
  suggested_action: string;
  status: string;
  assigned_to_user_id?: string | null;
  notes?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface SeoCompetitorDTO {
  id: string;
  website_id?: string | null;
  business_id: string;
  competitor_name: string;
  competitor_domain: string;
  competitor_url: string;
  last_analyzed_at?: string | null;
  latest_health_score?: number | null;
  latest_snapshot_json: Record<string, unknown>;
  created_at: string;
}

export interface SeoSocialOptimizationReportDTO {
  id: string;
  business_id: string;
  platform: string;
  account_ref: string;
  account_name: string;
  profile_completeness_score: number;
  publishing_consistency_score: number;
  discoverability_score: number;
  posts_last_30d: number;
  bio_recommendations_json: string[];
  hashtag_suggestions_json: string[];
  media_recommendations_json: string[];
  link_optimization_json: Record<string, unknown>;
  limitations_note: string;
  created_at: string;
}

export interface SeoDashboardDTO {
  period: {
    preset: string;
    start_date: string;
    end_date: string;
    previous_start_date?: string | null;
    previous_end_date?: string | null;
    timezone_name: string;
  };
  kpis: {
    websites_monitored: number;
    audits_completed: number;
    avg_site_health_score: number | null;
    critical_issues: number;
    resolved_issues: number;
    open_recommendations: number;
    keywords_tracked: number;
    search_impressions: number | null;
    search_clicks: number | null;
    search_ctr_pct: number | null;
    avg_search_position: number | null;
    search_availability_status: string;
    organic_sessions: number | null;
    organic_conversions: number | null;
    ga4_availability_status: string;
    social_profile_health_score: number | null;
    social_availability_status: string;
  };
  score_disclaimer: string;
}

export interface LandingPageCroTipDTO {
  rank: number;
  category: string;
  impact: "HIGH" | "MEDIUM" | "LOW" | string;
  title: string;
  current_issue: string;
  recommended_fix: string;
  copy_rewrite?: string | null;
}

export interface LandingPageCroAnalyzeResponseDTO {
  url: string;
  final_url: string;
  status_code: number;
  response_time_ms: number;
  provider_key: string;
  model_key: string;
  is_sandbox: boolean;
  tokens_used: number;
  failover_trail: Array<Record<string, unknown>>;
  overall_score: number;
  dimension_scores: Record<string, number>;
  roast_summary: string;
  strengths: string[];
  critical_blockers: string[];
  optimization_tips: LandingPageCroTipDTO[];
  page_signals: Record<string, unknown>;
  saved_recommendation_ids: string[];
}
