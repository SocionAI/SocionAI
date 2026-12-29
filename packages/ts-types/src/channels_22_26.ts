// Channels Integrations DTOs (Prompts 17, 22-26) synchronized with FastAPI Pydantic schemas

export interface ProviderCapability {
  id: string;
  provider_id: string;
  capability_key: string;
  display_name: string;
  access_type: string;
  required_scopes: string[];
  api_availability: string;
  is_supported: boolean;
  access_restrictions?: string | null;
  app_review_required: boolean;
  app_review_notes?: string | null;
  limitations?: string | null;
  supported_account_types: string[];
  implementation_status: string;
}

export interface OAuthAuthorizeResponse {
  provider_key: string;
  authorization_url: string;
  state: string;
  flow_type: string;
  pkce_enabled: boolean;
  expires_at: string;
  redirect_uri: string;
  requested_scopes: string[];
}

export interface UnifiedCalendarItem {
  id: string;
  platform: string;
  provider_key: string;
  business_id?: string | null;
  location_id?: string | null;
  target_label?: string | null;
  title: string;
  summary?: string | null;
  post_type: string;
  status: string;
  scheduled_at?: string | null;
  published_at?: string | null;
  created_at: string;
  external_id?: string | null;
  permalink?: string | null;
  privacy_status?: string | null;
}

// ── YouTube (Prompt 22) ──
export interface YouTubeChannel {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  google_account_sub?: string | null;
  google_email?: string | null;
  google_name?: string | null;
  channel_id: string;
  title: string;
  description?: string | null;
  custom_url?: string | null;
  thumbnails_json: Record<string, unknown>;
  country?: string | null;
  default_language?: string | null;
  published_at?: string | null;
  uploads_playlist_id?: string | null;
  privacy_status?: string | null;
  is_linked_brand_account: boolean;
  is_verified_for_custom_thumbnails: boolean;
  subscriber_count: number;
  video_count: number;
  view_count: number;
  hidden_subscriber_count: boolean;
  granted_scopes_json: string[];
  sync_interval_seconds: number;
  websub_subscribed: boolean;
  websub_lease_seconds?: number | null;
  websub_expires_at?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface YouTubeBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  channel_db_id: string;
  integration_mapping_id?: string | null;
  is_active: boolean;
  is_default_for_publishing: boolean;
  created_at: string;
  channel?: YouTubeChannel | null;
}

export interface YouTubeUploadSession {
  id: string;
  organization_id: string;
  channel_db_id: string;
  media_ref_token: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  bytes_uploaded: number;
  total_bytes: number;
  chunk_size_bytes: number;
  upload_state: string;
  attempt_count: number;
  max_attempts: number;
  last_error?: string | null;
  expires_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface YouTubeVideo {
  id: string;
  organization_id: string;
  channel_db_id: string;
  business_id: string;
  location_id?: string | null;
  upload_session_id?: string | null;
  youtube_video_id?: string | null;
  watch_url?: string | null;
  title: string;
  description: string;
  tags_json: string[];
  category_id: string;
  default_language?: string | null;
  made_for_kids: boolean;
  requested_privacy_status: string;
  privacy_status: string;
  lifecycle_status: string;
  scheduled_at?: string | null;
  use_native_publish_at: boolean;
  published_at?: string | null;
  upload_progress_pct: number;
  processing_status: string;
  processing_progress_json: Record<string, unknown>;
  is_short_candidate: boolean;
  aspect_ratio?: string | null;
  duration_seconds?: number | null;
  thumbnail_uploaded: boolean;
  thumbnail_url?: string | null;
  caption_tracks_json: Array<Record<string, unknown>>;
  statistics_json: Record<string, unknown>;
  retry_count: number;
  last_synced_at?: string | null;
  sanitized_error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface YouTubeComment {
  id: string;
  organization_id: string;
  channel_db_id: string;
  video_db_id?: string | null;
  business_id?: string | null;
  youtube_video_id: string;
  youtube_comment_id: string;
  youtube_thread_id?: string | null;
  parent_comment_id?: string | null;
  is_top_level: boolean;
  author_display_name: string;
  author_channel_id?: string | null;
  author_profile_image_url?: string | null;
  text_display: string;
  text_original: string;
  like_count: number;
  reply_count: number;
  moderation_status: string;
  can_reply: boolean;
  published_at_remote?: string | null;
  updated_at_remote?: string | null;
  last_replied_at?: string | null;
  ai_suggested_reply?: string | null;
  created_at: string;
}

export interface YouTubePlaylist {
  id: string;
  organization_id: string;
  channel_db_id: string;
  youtube_playlist_id: string;
  title: string;
  description?: string | null;
  privacy_status: string;
  item_count: number;
  thumbnail_url?: string | null;
  default_language?: string | null;
  published_at?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface YouTubePlaylistItem {
  id: string;
  organization_id: string;
  playlist_db_id: string;
  video_db_id?: string | null;
  youtube_playlist_item_id: string;
  youtube_video_id: string;
  position: number;
  title?: string | null;
  added_at?: string | null;
  created_at: string;
}

export interface YouTubeAnalyticsRecord {
  id: string;
  organization_id: string;
  channel_db_id: string;
  video_db_id?: string | null;
  youtube_video_id?: string | null;
  report_scope: string;
  dimension_type: string;
  dimension_value: string;
  period_start: string;
  period_end: string;
  views: number;
  estimated_minutes_watched: number;
  average_view_duration: number;
  average_view_percentage?: number | null;
  subscribers_gained: number;
  subscribers_lost: number;
  likes: number;
  dislikes: number;
  comments: number;
  shares: number;
  videos_added_to_playlists: number;
  videos_removed_from_playlists: number;
  unavailable_metrics_json: Record<string, string>;
  metrics_json: Record<string, unknown>;
  data_latency_hours: number;
  created_at: string;
}

export interface YouTubeSyncLog {
  id: string;
  organization_id: string;
  channel_db_id?: string | null;
  sync_type: string;
  status: string;
  items_processed: number;
  quota_units_consumed: number;
  upload_calls_consumed: number;
  api_calls_made: number;
  cursor_value?: string | null;
  started_at: string;
  completed_at?: string | null;
  sanitized_error?: string | null;
  details_json: Record<string, unknown>;
}

export interface YouTubeStatusSummary {
  connected: boolean;
  connections_count: number;
  channels_count: number;
  active_mappings_count: number;
  videos_count: number;
  published_videos_count: number;
  scheduled_videos_count: number;
  comments_count: number;
  playlists_count: number;
  analytics_records_count: number;
  quota_units_used_today: number;
  quota_daily_limit: number;
  upload_calls_used_today: number;
  upload_daily_limit: number;
  app_verified: boolean;
  sandbox_mode: boolean;
}

// ── Pinterest (Prompt 23) ──
export interface PinterestAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  pinterest_user_id: string;
  username: string;
  display_name?: string | null;
  business_name?: string | null;
  account_type: string;
  profile_url?: string | null;
  profile_image_url?: string | null;
  website_url?: string | null;
  about?: string | null;
  access_tier: string;
  follower_count: number;
  following_count: number;
  board_count: number;
  pin_count: number;
  monthly_views: number;
  granted_scopes_json: string[];
  sync_interval_seconds: number;
  last_synced_at?: string | null;
  next_sync_at?: string | null;
  last_discovered_at: string;
  created_at: string;
}

export interface PinterestBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  pinterest_account_db_id: string;
  integration_mapping_id?: string | null;
  is_active: boolean;
  is_default_for_publishing: boolean;
  created_at: string;
}

export interface PinterestBoard {
  id: string;
  organization_id: string;
  pinterest_account_db_id: string;
  business_id?: string | null;
  board_id: string;
  name: string;
  description?: string | null;
  privacy: string;
  owner_username?: string | null;
  cover_image_url?: string | null;
  pin_count: number;
  follower_count: number;
  board_pins_modified_at?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface PinterestMediaPresignResult {
  media_upload_id: string;
  media_ref_token: string;
  media_kind: string;
  presigned_upload_url: string;
  expires_in_seconds: number;
  upload_state: string;
}

export interface PinterestMediaUpload {
  id: string;
  organization_id: string;
  pinterest_account_db_id: string;
  media_ref_token: string;
  media_kind: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  pinterest_media_id?: string | null;
  upload_state: string;
  processing_details_json: Record<string, unknown>;
  last_error?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface PinterestPin {
  id: string;
  organization_id: string;
  pinterest_account_db_id: string;
  board_db_id: string;
  business_id: string;
  location_id?: string | null;
  media_upload_id?: string | null;
  pinterest_pin_id?: string | null;
  remote_board_id: string;
  board_section_id?: string | null;
  title?: string | null;
  description?: string | null;
  link_url?: string | null;
  alt_text?: string | null;
  dominant_color?: string | null;
  media_source_type: string;
  media_url?: string | null;
  carousel_items_json: Array<Record<string, unknown>>;
  cover_image_url?: string | null;
  cover_image_key_frame_time_ms?: number | null;
  pin_url?: string | null;
  lifecycle_status: string;
  is_trial_restricted: boolean;
  scheduled_at?: string | null;
  published_at?: string | null;
  pin_metrics_json: Record<string, unknown>;
  retry_count: number;
  last_attempt_at?: string | null;
  last_synced_at?: string | null;
  sanitized_error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PinterestAnalyticsRecord {
  id: string;
  organization_id: string;
  pinterest_account_db_id: string;
  board_db_id?: string | null;
  pin_db_id?: string | null;
  pinterest_pin_id?: string | null;
  report_scope: string;
  date_key: string;
  period_start: string;
  period_end: string;
  impressions: number;
  pin_clicks: number;
  outbound_clicks: number;
  saves: number;
  engagement: number;
  engagement_rate?: number | null;
  save_rate?: number | null;
  pin_click_rate?: number | null;
  outbound_click_rate?: number | null;
  video_mrc_views: number;
  video_avg_watch_time: number;
  video_v50_watch_time: number;
  quartile_95_percent_view: number;
  unavailable_metrics_json: Record<string, string>;
  metrics_json: Record<string, unknown>;
  created_at: string;
}

export interface PinterestAnalyticsQueryResult {
  account_db_id: string;
  account_type: string;
  scope: string;
  start_date: string;
  end_date: string;
  derived_rollup: boolean;
  summary_metrics: Record<string, unknown>;
  unavailable_metrics: Record<string, string>;
  records: PinterestAnalyticsRecord[];
}

export interface PinterestStatus {
  connected: boolean;
  connections_count: number;
  accounts_count: number;
  active_mappings_count: number;
  boards_count: number;
  pins_count: number;
  published_pins_count: number;
  scheduled_pins_count: number;
  failed_pins_count: number;
  analytics_records_count: number;
  access_tier: string;
  continuous_refresh: boolean;
  sandbox_mode: boolean;
}

export interface PinterestSyncLog {
  id: string;
  organization_id: string;
  pinterest_account_db_id?: string | null;
  sync_type: string;
  rate_limit_category: string;
  status: string;
  items_processed: number;
  api_calls_made: number;
  rate_limit_remaining?: number | null;
  cursor_value?: string | null;
  started_at: string;
  completed_at?: string | null;
  sanitized_error?: string | null;
  details_json: Record<string, unknown>;
}

// ── WhatsApp (Prompt 24) ──
export interface WhatsAppPhoneNumber {
  id: string;
  organization_id: string;
  whatsapp_account_db_id: string;
  connection_id: string;
  phone_number_id: string;
  display_phone_number: string;
  verified_name: string;
  name_status: string;
  quality_rating: string;
  code_verification_status: string;
  platform_type: string;
  throughput_level: string;
  throughput_mps: number;
  is_registered: boolean;
  registered_at?: string | null;
  registration_deadline_at?: string | null;
  two_step_pin_configured: boolean;
  business_profile_json: Record<string, unknown>;
  status: string;
  created_at: string;
}

export interface WhatsAppAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  waba_id: string;
  name: string;
  business_id_meta?: string | null;
  currency: string;
  timezone_id?: string | null;
  account_review_status: string;
  business_verification_status: string;
  messaging_limit_tier: string;
  daily_portfolio_limit: number;
  onboarding_method: string;
  embedded_signup_completed_at?: string | null;
  is_app_subscribed: boolean;
  webhook_subscribed_at?: string | null;
  last_synced_at?: string | null;
  granted_scopes_json: string[];
  phone_numbers: WhatsAppPhoneNumber[];
  created_at: string;
}

export interface WhatsAppBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  whatsapp_account_db_id: string;
  whatsapp_phone_db_id: string;
  is_active: boolean;
  is_default_sender: boolean;
  created_at: string;
}

export interface WhatsAppTemplate {
  id: string;
  organization_id: string;
  whatsapp_account_db_id: string;
  external_template_id?: string | null;
  name: string;
  language: string;
  category: string;
  sub_category?: string | null;
  status: string;
  quality_score: string;
  rejected_reason?: string | null;
  header_type?: string | null;
  body_text: string;
  footer_text?: string | null;
  components_json: Array<Record<string, unknown>>;
  variable_names_json: string[];
  last_synced_at?: string | null;
  created_at: string;
}

export interface WhatsAppContact {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  phone_e164: string;
  wa_id?: string | null;
  profile_name?: string | null;
  opt_in_status: string;
  opt_in_source?: string | null;
  opt_in_at?: string | null;
  opt_out_at?: string | null;
  opt_out_reason?: string | null;
  marketing_cooldown_until?: string | null;
  last_inbound_at?: string | null;
  last_outbound_at?: string | null;
  tags_json: string[];
  created_at: string;
}

export interface WhatsAppConversation {
  id: string;
  organization_id: string;
  whatsapp_phone_db_id: string;
  contact_db_id: string;
  business_id?: string | null;
  location_id?: string | null;
  assigned_user_id?: string | null;
  status: string;
  last_inbound_at?: string | null;
  window_expires_at?: string | null;
  free_entry_point_expires_at?: string | null;
  referral_source_type?: string | null;
  last_message_at?: string | null;
  last_message_preview?: string | null;
  unread_count: number;
  window_open?: boolean;
  free_entry_point_active?: boolean;
  contact?: WhatsAppContact | null;
  created_at: string;
}

export interface WhatsAppMessage {
  id: string;
  organization_id: string;
  conversation_db_id: string;
  whatsapp_phone_db_id: string;
  contact_db_id: string;
  template_db_id?: string | null;
  media_asset_db_id?: string | null;
  campaign_db_id?: string | null;
  direction: string;
  message_type: string;
  wa_message_id?: string | null;
  delivery_status: string;
  pricing_category?: string | null;
  estimated_cost_usd: string;
  billed_cost_usd: string;
  is_billable: boolean;
  text_body?: string | null;
  payload_json: Record<string, unknown>;
  error_code?: string | null;
  error_message?: string | null;
  sent_at?: string | null;
  delivered_at?: string | null;
  read_at?: string | null;
  failed_at?: string | null;
  created_at: string;
}

export interface WhatsAppCampaign {
  id: string;
  organization_id: string;
  whatsapp_phone_db_id: string;
  template_db_id: string;
  business_id?: string | null;
  name: string;
  status: string;
  scheduled_for?: string | null;
  timezone_name?: string;
  min_delay_seconds?: number;
  max_delay_seconds?: number;
  batch_size?: number;
  batch_break_seconds?: number;
  daily_send_cap?: number | null;
  warmup_enabled?: boolean;
  auto_pause_on_quality_drop?: boolean;
  rotation_phone_ids_json?: string[];
  paused_reason?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  total_recipients: number;
  sent_count: number;
  delivered_count: number;
  read_count: number;
  failed_count: number;
  suppressed_131049_count: number;
  opt_out_skipped_count: number;
  sanitized_error?: string | null;
  created_at: string;
}

export interface WhatsAppWalletAccount {
  id: string;
  organization_id: string;
  currency: string;
  available_balance_usd: string;
  reserved_balance_usd: string;
  lifetime_credited_usd: string;
  lifetime_spent_usd: string;
  low_balance_threshold_usd: string;
  auto_pause_on_zero: boolean;
  updated_at: string;
}

export interface WhatsAppWalletTransaction {
  id: string;
  organization_id: string;
  wallet_id: string;
  message_db_id?: string | null;
  transaction_type: string;
  amount_usd: string;
  balance_after_usd: string;
  idempotency_key?: string | null;
  description: string;
  created_at: string;
}

export interface WhatsAppNotification {
  id: string;
  organization_id: string;
  whatsapp_account_db_id?: string | null;
  whatsapp_phone_db_id?: string | null;
  conversation_db_id?: string | null;
  notification_type: string;
  severity: string;
  title: string;
  message: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface WhatsAppAnalyticsSummary {
  whatsapp_account_db_id: string;
  waba_id: string;
  pricing_model: string;
  total_volume: number;
  total_cost_usd: string;
  records: Array<Record<string, unknown>>;
}

export interface WhatsAppStatusSummary {
  provider_key: string;
  api_version: string;
  sandbox_mode: boolean;
  connected_wabas_count: number;
  registered_phones_count: number;
  mappings_count: number;
  approved_templates_count: number;
  open_conversations_count: number;
  active_windows_count: number;
  unread_notifications_count: number;
  wallet_available_usd: string;
  latest_connection_status?: string | null;
  official_groups_api_enabled?: boolean;
}

export interface WhatsAppCampaignRecipientInput {
  phone_e164: string;
  profile_name?: string | null;
  variables: Record<string, string>;
}

export interface WhatsAppCampaignParseRecipientsResponse {
  headers: string[];
  total_rows: number;
  valid_count: number;
  invalid_count: number;
  duplicate_count: number;
  rows: WhatsAppCampaignRecipientInput[];
  sample_errors: string[];
}

export interface WhatsAppCampaignFunnel {
  campaign_id: string;
  campaign_name: string;
  status: string;
  total_recipients: number;
  pending_count: number;
  sent_count: number;
  delivered_count: number;
  read_count: number;
  replied_count: number;
  failed_count: number;
  suppressed_131049_count: number;
  opt_out_skipped_count: number;
  delivery_rate_pct: number;
  read_rate_pct: number;
  reply_rate_pct: number;
  failure_rate_pct: number;
}

export interface WhatsAppCampaignRecipient {
  id: string;
  campaign_db_id: string;
  contact_db_id: string;
  message_db_id?: string | null;
  recipient_phone_e164: string;
  status: string;
  error_code?: string | null;
  retry_count: number;
  resolved_vars_json: Record<string, unknown>;
}

export interface WhatsAppGroupsEligibility {
  feature_flag: string;
  enabled: boolean;
  eligible_account_type: string;
  join_model: string;
  max_participants_per_group: number;
  max_groups_per_phone: number;
  required_webhook_fields: string[];
  required_permissions: string[];
  unsupported_features: string[];
  consumer_group_scraping_allowed: boolean;
  policy_note: string;
}

export interface WhatsAppPhoneAiConfig {
  phone_db_id: string;
  display_phone_number: string;
  ai_auto_reply_enabled: boolean;
  ai_mode: "DRAFT_ONLY" | "AUTONOMOUS";
  ai_knowledge_base_id?: string | null;
  ai_confidence_threshold: number;
  ai_handoff_keywords_json: string[];
}

export interface WhatsAppPhoneAiTestResponse {
  phone_db_id: string;
  ai_mode: string;
  confidence_score: number;
  handoff_required: boolean;
  handoff_reason?: string | null;
  auto_send_allowed: boolean;
  suggested_reply: string;
  citations: Array<Record<string, unknown>>;
}

export interface WhatsAppDripSequence {
  id: string;
  organization_id: string;
  whatsapp_phone_db_id: string;
  name: string;
  description?: string | null;
  is_active: boolean;
  stop_on_reply: boolean;
  stop_on_opt_out: boolean;
  steps_json: Array<{
    step_order: number;
    delay_hours: number;
    template_db_id: string;
    variables_payload?: Record<string, unknown>;
  }>;
  total_enrolled: number;
  total_completed: number;
  total_exited_reply: number;
  total_exited_opt_out: number;
  created_at: string;
}

export interface WhatsAppDripExecuteSummary {
  processed: number;
  sent: number;
  completed: number;
  exited_reply: number;
  exited_opt_out: number;
  failed: number;
}

export interface WhatsAppLeadRadarItem {
  conversation_id: string;
  contact_id: string;
  phone_e164: string;
  profile_name?: string | null;
  whatsapp_phone_db_id: string;
  last_activity_at: string;
  idle_hours: number;
  urgency: "WARM" | "COOLING" | "COLD";
  window_24h_open: boolean;
  recommended_action: "FREEFORM_NUDGE" | "APPROVED_TEMPLATE";
  opt_in_status: string;
}

export interface WhatsAppLeadRadarResponse {
  idle_hours_threshold: number;
  total_cold_chats: number;
  warm_count: number;
  cooling_count: number;
  cold_count: number;
  items: WhatsAppLeadRadarItem[];
}

// ── Google Ads (Prompt 25) ──
export interface GoogleAdsStatusSummary {
  provider_key: string;
  api_version: string;
  sandbox_mode: boolean;
  sandbox_scenario: string;
  project_access_level: string;
  developer_token_configured: boolean;
  developer_token_sunset_note: string;
  spend_disclaimer: string;
  connected_accounts_count: number;
  manager_accounts_count: number;
  campaigns_count: number;
  active_campaigns_count: number;
  pending_approval_campaigns_count: number;
  conversion_actions_count: number;
  latest_connection_id?: string | null;
  latest_connection_status?: string | null;
}

export interface GoogleAdsAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  customer_id: string;
  resource_name: string;
  descriptive_name: string;
  is_manager: boolean;
  manager_customer_id?: string | null;
  login_customer_id?: string | null;
  hierarchy_level: number;
  currency_code: string;
  time_zone: string;
  account_status: string;
  is_test_account: boolean;
  billing_configured: boolean;
  project_access_level: string;
  last_synced_at?: string | null;
  granted_scopes_json: string[];
  created_at: string;
}

export interface GoogleAdsBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  google_ads_account_db_id: string;
  max_daily_budget_micros?: number | null;
  is_active: boolean;
  created_at: string;
}

export interface GoogleAdsCampaign {
  id: string;
  organization_id: string;
  google_ads_account_db_id: string;
  budget_db_id?: string | null;
  business_id?: string | null;
  location_id?: string | null;
  socionai_campaign_ref?: string | null;
  external_campaign_id: string;
  resource_name: string;
  name: string;
  advertising_channel_type: string;
  advertising_channel_sub_type?: string | null;
  campaign_status: string;
  serving_status: string;
  approval_state: string;
  contains_eu_political_advertising: string;
  bidding_strategy_type: string;
  target_cpa_micros?: number | null;
  target_roas?: number | null;
  daily_budget_micros: number;
  daily_budget_formatted?: string;
  currency_code: string;
  start_date?: string | null;
  end_date?: string | null;
  network_settings_json: Record<string, unknown>;
  targeting_json: Record<string, unknown>;
  spend_confirmed_at?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface GoogleAdsAdGroup {
  id: string;
  organization_id: string;
  google_ads_account_db_id: string;
  google_ads_campaign_db_id: string;
  external_ad_group_id: string;
  resource_name: string;
  name: string;
  ad_group_type: string;
  status: string;
  cpc_bid_micros?: number | null;
  cpm_bid_micros?: number | null;
  is_asset_group: boolean;
  created_at: string;
}

export interface GoogleAdsAd {
  id: string;
  organization_id: string;
  google_ads_account_db_id: string;
  google_ads_campaign_db_id: string;
  google_ads_ad_group_db_id: string;
  external_ad_id: string;
  resource_name: string;
  ad_type: string;
  status: string;
  policy_approval_status: string;
  policy_review_status: string;
  headlines_json: Array<Record<string, unknown>>;
  descriptions_json: Array<Record<string, unknown>>;
  final_urls_json: string[];
  path1?: string | null;
  path2?: string | null;
  business_name?: string | null;
  call_to_action_text?: string | null;
  created_at: string;
}

export interface GoogleAdsKeyword {
  id: string;
  organization_id: string;
  google_ads_account_db_id: string;
  google_ads_campaign_db_id: string;
  google_ads_ad_group_db_id?: string | null;
  external_criterion_id: string;
  resource_name: string;
  text: string;
  match_type: string;
  is_negative: boolean;
  status: string;
  cpc_bid_micros?: number | null;
  created_at: string;
}

export interface GoogleAdsConversionAction {
  id: string;
  organization_id: string;
  google_ads_account_db_id: string;
  external_conversion_action_id: string;
  resource_name: string;
  name: string;
  category: string;
  action_type: string;
  status: string;
  counting_type: string;
  attribution_model: string;
  primary_for_goal: boolean;
  all_conversions: number;
  all_conversions_value: number;
  tag_setup_notes: string;
  last_synced_at?: string | null;
}

export interface GoogleAdsReportSummary {
  currency_code: string;
  entity_level: string;
  operations_consumed?: number;
  total_impressions?: number;
  total_clicks?: number;
  total_cost_micros?: number;
  total_cost_formatted?: string;
  total_conversions?: number;
  total_conversions_value?: number;
  blended_ctr?: number;
  blended_roas?: number | null;
  previous_period_comparison?: Record<string, unknown> | null;
  records?: Array<Record<string, unknown>>;
}

// ── Google Analytics 4 (Prompt 26) ──
export interface GoogleAnalyticsStatusSummary {
  provider_key: string;
  data_api_version: string;
  admin_api_version: string;
  sandbox_mode: boolean;
  sandbox_scenario: string;
  required_scope: string;
  freshness_notice: string;
  quota_policy: Record<string, number>;
  connected_accounts_count: number;
  connected_properties_count: number;
  mapped_properties_count: number;
  saved_report_definitions_count: number;
  insufficient_permission_properties_count: number;
  last_synced_at?: string | null;
}

export interface GoogleAnalyticsAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  account_id: string;
  resource_name: string;
  display_name: string;
  region_code?: string | null;
  last_synced_at?: string | null;
  created_at: string;
}

export interface GoogleAnalyticsDataStream {
  id: string;
  organization_id: string;
  google_analytics_property_db_id: string;
  stream_id: string;
  resource_name: string;
  stream_type: string;
  display_name: string;
  measurement_id?: string | null;
  firebase_app_id?: string | null;
  default_uri?: string | null;
  enhanced_measurement_enabled: boolean;
  stream_create_time?: string | null;
  created_at: string;
}

export interface GoogleAnalyticsProperty {
  id: string;
  organization_id: string;
  google_analytics_account_db_id: string;
  connection_id: string;
  property_id: string;
  resource_name: string;
  parent_account_id: string;
  display_name: string;
  property_type: string;
  service_level: string;
  time_zone: string;
  currency_code: string;
  industry_category?: string | null;
  property_create_time?: string | null;
  ecommerce_enabled: boolean;
  google_signals_active: boolean;
  has_insufficient_permissions: boolean;
  access_status: string;
  data_retention_event_ttl?: string | null;
  last_synced_at?: string | null;
  last_data_freshness_at?: string | null;
  freshness_lag_hours: number;
  custom_dimensions_json: Array<Record<string, unknown>>;
  custom_metrics_json: Array<Record<string, unknown>>;
  key_events_json: Array<Record<string, unknown>>;
  google_ads_links_json: Array<Record<string, unknown>>;
  created_at: string;
}

export interface GoogleAnalyticsBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  google_analytics_property_db_id: string;
  integration_mapping_id?: string | null;
  website_url?: string | null;
  app_identifier?: string | null;
  mapping_label?: string | null;
  is_primary: boolean;
  is_active: boolean;
  created_at: string;
}

export interface GA4ReportDefinition {
  id: string;
  organization_id: string;
  google_analytics_property_db_id: string;
  name: string;
  description?: string | null;
  report_category: string;
  dimensions_json: string[];
  metrics_json: string[];
  date_range_start: string;
  date_range_end: string;
  dimension_filter_json?: Record<string, unknown> | null;
  order_bys_json: Array<Record<string, unknown>>;
  row_limit: number;
  compatibility_verified: boolean;
  compatibility_warnings_json: string[];
  is_scheduled: boolean;
  schedule_frequency: string;
  last_executed_at?: string | null;
  created_at: string;
}

export interface GA4ReportExecutionResult {
  category: string;
  property_name: string;
  currency_code: string;
  time_zone: string;
  window_minutes?: number;
  freshness_notice?: string;
  quota: {
    core_tokens_consumed?: number;
    core_tokens_remaining?: number | string | null;
  };
  metadata?: {
    subjectToThresholding?: boolean;
  };
  dimensions: string[];
  metrics: string[];
  row_count: number;
  rows: Array<{
    dimensions: Record<string, string>;
    metrics: Record<string, string>;
  }>;
}

export interface GA4GoogleAdsAttributionComparison {
  is_google_ads_linked: boolean;
  attribution_disclaimer: string;
  linked_google_ads_customer_ids: string[];
  socionai_google_ads_campaigns: Array<Record<string, unknown>>;
}

export interface CrossPlatformAnalyticsSummary {
  aggregation_policy: string;
  providers_covered: string[];
  records: Array<Record<string, unknown>>;
}
