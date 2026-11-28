// AI Creative Studio (Prompt 27) & Omnichannel Publishing Scheduler (Prompt 28) DTOs

export interface AiModelCapabilityDTO {
  capability_key: string;
  is_supported: boolean;
  constraints_json?: Record<string, unknown>;
  notes?: string | null;
}

export interface AiModelDTO {
  id: string;
  provider_key: string;
  model_key: string;
  display_name: string;
  modality: string;
  max_context_tokens: number;
  max_output_tokens: number;
  supported_aspect_ratios?: string[];
  supported_resolutions?: string[];
  supports_streaming: boolean;
  supports_json_schema: boolean;
  input_cost_per_1m_usd?: string | null;
  output_cost_per_1m_usd?: string | null;
  unit_cost_usd?: string | null;
  pricing_verified: boolean;
  pricing_source?: string | null;
  is_default_for_modality: boolean;
  is_active: boolean;
  capabilities?: AiModelCapabilityDTO[];
}

export interface AiProviderDTO {
  id: string;
  provider_key: string;
  display_name: string;
  vendor_name: string;
  description?: string | null;
  requires_api_key: boolean;
  supports_text: boolean;
  supports_structured_json: boolean;
  supports_image: boolean;
  supports_video: boolean;
  supports_embeddings: boolean;
  health_status: string;
  last_health_check_at?: string | null;
  default_timeout_seconds: number;
  default_priority: number;
  is_active: boolean;
  is_sandbox_fallback_active?: boolean;
  is_configured?: boolean;
  has_env_key?: boolean;
  has_org_key?: boolean;
  api_key_masked?: string | null;
  custom_base_url?: string | null;
  preferred_model_key?: string | null;
  fallback_priority?: number;
  timeout_seconds?: number;
  max_retries?: number;
  rate_limit_rpm?: number;
  is_enabled?: boolean;
  last_tested_at?: string | null;
  last_test_status?: string | null;
  last_test_message?: string | null;
  models?: AiModelDTO[];
}

export interface AiBrandVoiceProfileDTO {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  name: string;
  voice_preset: string;
  is_default: boolean;
  preferred_language: string;
  target_audience?: string | null;
  communication_style?: string | null;
  brand_guidelines_override?: string | null;
  approved_terminology_json: string[];
  restricted_terminology_json: string[];
  preferred_ctas_json: string[];
  approved_claims_json: string[];
  custom_instructions?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AiPromptSummaryDTO {
  id: string;
  is_system_builtin: boolean;
  confidential_system_prompt_hidden?: boolean;
  organization_id?: string | null;
  business_id?: string | null;
  name: string;
  slug: string;
  category: string;
  description?: string | null;
  user_instructions: string;
  variables?: string[];
  output_format: string;
  active_version_number?: number;
  is_enabled?: boolean;
  is_default_override?: boolean;
  model_config_json?: Record<string, unknown>;
  updated_at?: string | null;
}

export interface AiPromptVersionDTO {
  id: string;
  prompt_template_id: string;
  version_number: number;
  has_confidential_system_instructions: boolean;
  user_instructions: string;
  model_config_json?: Record<string, unknown>;
  output_format: string;
  change_notes?: string | null;
  created_at: string;
}

export interface AiContentFolderDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  parent_folder_id?: string | null;
  name: string;
  description?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AiContentVersionDTO {
  id: string;
  content_id: string;
  version_number: number;
  edit_action: string;
  title: string;
  headline?: string | null;
  body_text: string;
  call_to_action?: string | null;
  hashtags_json?: string[];
  seo_keywords_json?: string[];
  structured_payload_json?: Record<string, unknown>;
  claims_requiring_verification_json?: string[];
  provider_key?: string | null;
  model_key?: string | null;
  change_summary?: string | null;
  created_at: string;
}

export interface AiGeneratedContentDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  folder_id?: string | null;
  job_id?: string | null;
  prompt_template_id?: string | null;
  brand_voice_profile_id?: string | null;
  title: string;
  content_type: string;
  category: string;
  platform: string;
  status: string;
  language: string;
  tone?: string | null;
  body_text: string;
  headline?: string | null;
  call_to_action?: string | null;
  hashtags_json: string[];
  seo_keywords_json: string[];
  seo_meta_title?: string | null;
  seo_meta_description?: string | null;
  structured_payload_json: Record<string, unknown>;
  claims_requiring_verification_json: string[];
  guardrail_warnings_json: string[];
  tags_json: string[];
  is_favorite: boolean;
  current_version_number: number;
  provider_key: string;
  model_key: string;
  is_sandbox_generated: boolean;
  human_review_required: boolean;
  approval_status?: string;
  active_approval_instance_id?: string | null;
  approved_version_number?: number | null;
  created_at: string;
  updated_at: string;
}

export interface AiGeneratedMediaAssetDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  job_id?: string | null;
  content_id?: string | null;
  brand_asset_id?: string | null;
  media_type: string;
  title: string;
  category: string;
  format_preset: string;
  aspect_ratio: string;
  width: number;
  height: number;
  mime_type: string;
  file_size_bytes: number;
  storage_key: string;
  presigned_url?: string | null;
  original_prompt: string;
  enhanced_prompt?: string | null;
  style_preset?: string | null;
  tags_json?: string[];
  provider_key: string;
  model_key: string;
  is_sandbox_generated: boolean;
  c2pa_provenance_json?: Record<string, unknown>;
  status: string;
  created_at: string;
}

export interface AiContentJobDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  job_type: string;
  status: string;
  provider_key?: string | null;
  model_key?: string | null;
  fallback_trail_json?: Array<Record<string, unknown>>;
  result_content_id?: string | null;
  result_media_id?: string | null;
  celery_task_id?: string | null;
  error_code?: string | null;
  sanitized_error?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface AiGenerateCopyResultDTO {
  job: AiContentJobDTO;
  items: AiGeneratedContentDTO[];
  total_tokens?: number;
  estimated_cost_usd?: string | null;
  cost_configured?: boolean;
}

export interface AiQuotaStatusDTO {
  feature_key: string;
  is_allowed: boolean;
  is_unlimited: boolean;
  allowance?: number | null;
  consumed: number;
  reserved: number;
  remaining?: number | null;
}

export interface AiUsageRecordDTO {
  id: string;
  business_id?: string | null;
  job_id?: string | null;
  provider_key: string;
  model_key: string;
  operation_type: string;
  modality: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  image_count: number;
  video_seconds: number;
  estimated_cost_usd?: string | null;
  cost_configured: boolean;
  status: string;
  is_sandbox: boolean;
  created_at: string;
}

export interface AiUsageSummaryDTO {
  organization_id: string;
  window_days: number;
  total_requests: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  image_count: number;
  video_seconds: number;
  verified_cost_usd?: string | null;
  cost_configured_requests: number;
  cost_unconfigured_requests: number;
  by_provider: Array<Record<string, unknown>>;
  by_operation: Array<Record<string, unknown>>;
  quotas: AiQuotaStatusDTO[];
  recent_records: AiUsageRecordDTO[];
}

export interface AiAdminOverviewDTO {
  environment?: string;
  environment_tier?: string;
  sandbox_mode: boolean;
  primary_text_provider?: string;
  fallback_text_providers?: string[];
  primary_image_provider?: string;
  primary_video_provider?: string;
  providers: Array<{
    id?: string;
    provider_key: string;
    display_name: string;
    vendor_name: string;
    api_base_url?: string;
    supports_text: boolean;
    supports_structured_json: boolean;
    supports_image: boolean;
    supports_video: boolean;
    health_status: string;
    last_health_check_at?: string | null;
    env_key_present: boolean;
    platform_key_source?: string;
    platform_api_key_masked?: string | null;
    default_timeout_seconds: number;
    default_priority: number;
    default_rate_limit_rpm?: number;
    is_active?: boolean;
    metadata_json?: Record<string, unknown>;
  }>;
  models: Array<{
    id?: string;
    provider_key: string;
    model_key: string;
    display_name: string;
    modality: string;
    max_context_tokens: number;
    pricing_verified: boolean;
    is_active?: boolean;
    is_default_for_modality?: boolean;
    capabilities: string[];
  }>;
  platform_usage_totals: {
    total_requests: number;
    total_tokens: number;
    total_images: number;
    total_video_seconds: number;
  };
}

// ── Omnichannel Publishing Scheduler (Prompt 28) ──
export interface PublishingDestinationDTO {
  provider_key: string;
  external_account_ref_id: string;
  integration_connection_id?: string | null;
  destination_label: string;
  account_type?: string | null;
  connection_status: string;
  business_id?: string | null;
  location_id?: string | null;
  is_eligible_to_publish: boolean;
  ineligible_reason?: string | null;
  granted_scopes?: string[];
  metadata?: Record<string, unknown>;
}

export interface PublishingTargetDTO {
  id: string;
  schedule_id: string;
  business_id: string;
  location_id?: string | null;
  provider_key: string;
  external_account_ref_id: string;
  destination_label: string;
  account_type?: string | null;
  platform_variant_payload_json?: Record<string, unknown>;
  media_asset_ids_json?: string[];
  warning_flags_json?: string[];
  status: string;
  timezone: string;
  scheduled_at_utc?: string | null;
  scheduled_local_iso?: string | null;
  queued_at?: string | null;
  started_at?: string | null;
  published_at?: string | null;
  external_post_id?: string | null;
  external_post_url?: string | null;
  downstream_entity_type?: string | null;
  downstream_entity_id?: string | null;
  attempt_count: number;
  max_attempts: number;
  next_retry_at?: string | null;
  last_error_code?: string | null;
  last_error_message?: string | null;
  ambiguous_provider_state: boolean;
  created_at: string;
  updated_at: string;
}

export interface ContentScheduleDTO {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  ai_content_id?: string | null;
  assigned_user_id?: string | null;
  created_by_user_id?: string | null;
  title: string;
  base_body: string;
  link_url?: string | null;
  hashtags_json: string[];
  media_asset_ids_json: string[];
  content_type: string;
  content_category: string;
  campaign_label?: string | null;
  timezone: string;
  scheduled_at_utc?: string | null;
  scheduled_local_iso?: string | null;
  is_immediate: boolean;
  aggregate_status: string;
  source_mode: string;
  current_version_number?: number;
  approval_status?: string;
  active_approval_instance_id?: string | null;
  approved_version_number?: number | null;
  approved_at?: string | null;
  reserved_publish_at?: string | null;
  created_at: string;
  updated_at: string;
  targets: PublishingTargetDTO[];
  warnings: string[];
}

export interface PublishingCalendarItemDTO {
  id: string;
  source_origin?: string;
  schedule_id?: string | null;
  target_id?: string | null;
  provider: string;
  entity_type: string;
  business_id?: string | null;
  location_id?: string | null;
  title?: string | null;
  text_preview?: string;
  status: string;
  destination_label?: string | null;
  content_type?: string | null;
  content_category?: string | null;
  campaign_label?: string | null;
  assigned_user_id?: string | null;
  timezone?: string;
  scheduled_at?: string | null;
  scheduled_local_iso?: string | null;
  published_at?: string | null;
  external_id?: string | null;
  permalink?: string | null;
  attempt_count?: number;
  max_attempts?: number;
  last_error?: string | null;
  created_at: string;
}

export interface PublishingCalendarResponseDTO {
  view_mode: string;
  anchor_date: string;
  timezone: string;
  range_start_utc: string;
  range_end_utc: string;
  total: number;
  items?: PublishingCalendarItemDTO[];
  schedules?: ContentScheduleDTO[];
}

export interface MediaPresignResponseDTO {
  media_asset_id: string;
  media_ref_token: string;
  presigned_upload_url: string;
  upload_state: string;
  expires_in_seconds: number;
}

export interface PublishingMediaAssetDTO {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  ai_media_asset_id?: string | null;
  media_kind: string;
  filename: string;
  mime_type: string;
  byte_length: number;
  width?: number | null;
  height?: number | null;
  duration_seconds?: number | null;
  aspect_ratio?: number | null;
  media_ref_token: string;
  upload_state: string;
  is_ai_generated: boolean;
  preview_url?: string | null;
  created_at: string;
}

export interface PreflightValidationResponseDTO {
  is_valid: boolean;
  results: Array<{
    provider_key: string;
    external_account_ref_id: string;
    destination_label?: string | null;
    is_valid: boolean;
    is_eligible: boolean;
    errors: string[];
    warnings: string[];
    character_count?: number;
    character_limit?: number;
  }>;
}

export interface PublishingQueueResponseDTO {
  total: number;
  counts_by_status: Record<string, number>;
  targets: PublishingTargetDTO[];
}

export interface PublishingAttemptDTO {
  id: string;
  target_id: string;
  attempt_number: number;
  execution_mode: string;
  status: string;
  external_post_id?: string | null;
  external_post_url?: string | null;
  error_code?: string | null;
  error_category?: string | null;
  sanitized_error?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface PublishingHistoryResponseDTO {
  summary: {
    total_attempts: number;
    published_count: number;
    failed_count: number;
    cancelled_count: number;
    requires_attention_count: number;
    failure_rate_percent: number;
    by_provider: Record<string, Record<string, number>>;
    daily_trend: Array<Record<string, unknown>>;
  };
  targets: PublishingTargetDTO[];
  recent_attempts: PublishingAttemptDTO[];
}

export interface PublishingAuditLogDTO {
  id: string;
  business_id?: string | null;
  location_id?: string | null;
  actor_user_id?: string | null;
  schedule_id?: string | null;
  target_id?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  severity: string;
  details_json?: Record<string, unknown>;
  created_at: string;
}

export interface PublishingNotificationDTO {
  id: string;
  business_id?: string | null;
  recipient_user_id?: string | null;
  schedule_id?: string | null;
  target_id?: string | null;
  approval_instance_id?: string | null;
  comment_id?: string | null;
  notification_type: string;
  severity: string;
  title: string;
  message: string;
  email_delivery_status: string;
  is_read: boolean;
  read_at?: string | null;
  metadata_json?: Record<string, unknown>;
  created_at: string;
}

export interface PublishingNotificationsResponseDTO {
  unread_count: number;
  items: PublishingNotificationDTO[];
}
