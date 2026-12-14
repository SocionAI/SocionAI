/** Shared TypeScript DTOs for Enterprise CRM, Lead Management & Customer Lifecycle (Prompt 35). */

export interface CrmSettingsDTO {
  id: string;
  organization_id: string;
  default_currency: string;
  auto_create_lead_from_inbox: boolean;
  inactive_customer_days: number;
  qualified_score_threshold: number;
  high_priority_score_threshold: number;
  duplicate_match_fields_json: string[];
  ai_capabilities_json: Record<string, boolean>;
  enabled_lead_statuses_json: string[];
  enabled_activity_types_json: string[];
  import_max_rows: number;
  export_expiry_hours: number;
  data_retention_days: number;
  updated_at: string;
}

export interface CrmLifecycleStageDTO {
  id: string;
  organization_id: string;
  stage_key: string;
  display_name: string;
  description?: string | null;
  display_order: number;
  is_system: boolean;
  is_active: boolean;
}

export interface CrmTagDTO {
  id: string;
  organization_id: string;
  name: string;
  slug: string;
  color_hex: string;
  description?: string | null;
}

export interface CrmCustomFieldDTO {
  id: string;
  organization_id: string;
  entity_type: string;
  field_key: string;
  label: string;
  field_type: string;
  options_json: string[];
  is_required: boolean;
  is_active: boolean;
  display_order: number;
}

export interface CrmCompanyDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  owner_user_id?: string | null;
  name: string;
  domain?: string | null;
  industry?: string | null;
  website?: string | null;
  phone?: string | null;
  email?: string | null;
  city?: string | null;
  country?: string | null;
  region?: string | null;
  status: string;
  tags_json: string[];
  created_at: string;
}

export interface CrmContactDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  company_id?: string | null;
  owner_user_id?: string | null;
  inbox_contact_id?: string | null;
  whatsapp_contact_id?: string | null;
  full_name: string;
  email?: string | null;
  phone_e164?: string | null;
  company_name?: string | null;
  job_title?: string | null;
  city?: string | null;
  country?: string | null;
  region?: string | null;
  contact_source: string;
  lifecycle_stage_key: string;
  customer_status: string;
  tags_json: string[];
  custom_fields_json: Record<string, unknown>;
  communication_preferences_json: Record<string, boolean>;
  consent_status: string;
  do_not_contact: boolean;
  pii_redacted: boolean;
  last_interaction_at?: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface CrmDuplicateCandidateDTO {
  contact_id: string;
  duplicate_contact_id: string;
  full_name: string;
  duplicate_full_name: string;
  match_reasons: string[];
  confidence: "HIGH" | "MEDIUM" | "LOW";
}

export interface CrmLeadSourceDTO {
  id: string;
  name: string;
  source_key: string;
  channel_type: string;
  provider_key?: string | null;
  default_score: number;
  is_active: boolean;
  capability_status: string;
}

export interface CrmScoringRuleDTO {
  id: string;
  name: string;
  rule_type: string;
  field_key: string;
  operator: string;
  expected_value?: string | null;
  score_delta: number;
  priority: number;
  is_active: boolean;
}

export interface CrmLeadDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  contact_id?: string | null;
  company_id?: string | null;
  campaign_id?: string | null;
  owner_user_id?: string | null;
  full_name: string;
  email?: string | null;
  phone_e164?: string | null;
  company_name?: string | null;
  source_key: string;
  platform?: string | null;
  status: string;
  lead_score: number;
  score_breakdown_json: Record<string, unknown>;
  ai_score?: number | null;
  ai_explanation_json: Record<string, unknown>;
  ai_reviewed_at?: string | null;
  consent_status: string;
  pii_redacted: boolean;
  last_activity_at?: string | null;
  converted_at?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface CrmPipelineStageDTO {
  id: string;
  pipeline_id: string;
  name: string;
  stage_key: string;
  display_order: number;
  default_probability: number;
  stage_type: "OPEN" | "WON" | "LOST";
  color_hex: string;
  is_active: boolean;
}

export interface CrmPipelineDTO {
  id: string;
  organization_id: string;
  name: string;
  description?: string | null;
  currency: string;
  is_default: boolean;
  is_active: boolean;
  stages: CrmPipelineStageDTO[];
}

export interface CrmOpportunityDTO {
  id: string;
  organization_id: string;
  pipeline_id: string;
  stage_id: string;
  contact_id?: string | null;
  company_id?: string | null;
  lead_id?: string | null;
  owner_user_id?: string | null;
  title: string;
  amount_cents: number;
  currency: string;
  probability: number;
  expected_close_date?: string | null;
  status: "OPEN" | "WON" | "LOST";
  win_loss_reason?: string | null;
  created_at: string;
}

export interface CrmActivityDTO {
  id: string;
  organization_id: string;
  contact_id?: string | null;
  lead_id?: string | null;
  opportunity_id?: string | null;
  assigned_user_id?: string | null;
  activity_type: string;
  title: string;
  description?: string | null;
  status: string;
  priority: string;
  due_at?: string | null;
  completed_at?: string | null;
  external_calendar_status: string;
  created_at: string;
}

export interface CrmTimelineItemDTO {
  id: string;
  source: string;
  event_type: string;
  title: string;
  summary?: string | null;
  occurred_at: string;
  metadata: Record<string, unknown>;
}

export interface CrmSegmentDTO {
  id: string;
  organization_id: string;
  name: string;
  description?: string | null;
  segment_mode: "DYNAMIC" | "STATIC";
  criteria_json: Record<string, unknown>;
  member_count: number;
  last_calculated_at?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface CrmAiAssistResponseDTO {
  capability: string;
  summary: string;
  recommendations: string[];
  factors: string[];
  draft_subject?: string | null;
  draft_body?: string | null;
  predicted_score?: number | null;
  requires_human_review: boolean;
  is_prediction: boolean;
  provider_key: string;
  model_key: string;
  prompt_tokens: number;
  completion_tokens: number;
}

export interface CrmAnalyticsDTO {
  total_contacts: number;
  total_leads: number;
  new_leads_over_time: Array<{ date: string; count: number }>;
  lead_source_performance: Array<{ source_key: string; total: number; qualified: number; converted: number }>;
  lead_conversion_rate_pct: number;
  lead_qualification_rate_pct: number;
  average_lead_response_hours?: number | null;
  pipeline_value_cents: number;
  won_revenue_cents: number;
  attributed_revenue_cents: number;
  opportunity_win_rate_pct: number;
  average_sales_cycle_days?: number | null;
  won_opportunities_count: number;
  lost_opportunities_count: number;
  customer_acquisition_cost_cents?: number | null;
  customer_retention_rate_pct?: number | null;
  customer_churn_rate_pct?: number | null;
  lifecycle_distribution: Array<{ stage_key: string; count: number }>;
  team_performance: Array<{ owner_user_id: string; leads: number; opportunities_won: number; won_revenue_cents: number }>;
  data_limitations: string[];
}

export interface CrmImportJobDTO {
  id: string;
  entity_type: string;
  filename: string;
  file_format: string;
  status: string;
  total_rows: number;
  valid_rows: number;
  created_count: number;
  updated_count: number;
  skipped_count: number;
  duplicate_count: number;
  error_count: number;
  preview_json: Array<Record<string, unknown>>;
  created_at: string;
}

export interface CrmExportJobDTO {
  id: string;
  entity_type: string;
  export_format: string;
  status: string;
  row_count: number;
  filename: string;
  file_size_bytes: number;
  expires_at?: string | null;
  created_at: string;
}

export interface CrmAdminOverviewDTO {
  organizations_total: number;
  crm_enabled_organizations: number;
  total_contacts: number;
  total_leads: number;
  qualified_leads: number;
  converted_leads: number;
  total_opportunities: number;
  won_opportunities: number;
  active_pipelines: number;
  active_segments: number;
  import_jobs_total: number;
  export_jobs_total: number;
  privacy_notice: string;
}
