export * from "./billing_auth";
export interface StandardEnvelope<T> {
  success: boolean;
  data: T;
  meta?: Record<string, unknown> | null;
}

export interface UserOrganizationSummary {
  organization_id: string;
  organization_name: string;
  org_type: string;
  role: string;
  status: string;
  /** Server-derived effective permissions; an empty array means no permissions. */
  effective_permissions?: string[];
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  is_platform_admin: boolean;
  platform_role?: string | null;
  phone_e164?: string | null;
  email_verified_at?: string | null;
  phone_verified_at?: string | null;
  account_status?: string;
  created_at?: string | null;
}

export interface AuthSessionData {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
  organizations: UserOrganizationSummary[];
  default_organization_id?: string | null;
}

export interface UserMeData {
  user: UserProfile;
  organizations: UserOrganizationSummary[];
}

export interface Organization {
  id: string;
  name: string;
  legal_name?: string | null;
  org_type: string;
  tax_id?: string | null;
  website?: string | null;
  primary_email?: string | null;
  primary_phone?: string | null;
  country?: string | null;
  timezone?: string | null;
  default_language?: string | null;
  currency?: string | null;
  address?: Record<string, unknown> | null;
  status: string;
  is_verified: boolean;
  created_by?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface OrganizationMember {
  id: string;
  organization_id: string;
  user_id: string;
  user_email?: string | null;
  user_full_name?: string | null;
  role: string;
  status: string;
  created_at?: string | null;
}

export interface OrganizationInvitation {
  id: string;
  organization_id: string;
  email: string;
  role: string;
  status: string;
  expires_at: string;
  invited_by?: string | null;
  created_at?: string | null;
}

export interface InvitationCreatedResult {
  invitation: OrganizationInvitation;
  invitation_token?: string | null;
}

export interface Team {
  id: string;
  organization_id: string;
  name: string;
  department?: string | null;
  description?: string | null;
  team_lead_id?: string | null;
  created_at?: string | null;
  member_count?: number;
}

export interface AgencyAccessRequest {
  id: string;
  agency_org_id: string;
  client_org_id: string;
  requested_by?: string | null;
  requested_permissions: string[];
  status: string;
  rejection_reason?: string | null;
  responded_by?: string | null;
  responded_at?: string | null;
  created_at?: string | null;
}

export interface AuditLogEntry {
  id: string;
  organization_id: string;
  actor_user_id?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  payload?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface Business {
  id: string;
  organization_id: string;
  name: string;
  legal_name?: string | null;
  slug: string;
  category_id?: string | null;
  industry_id?: string | null;
  website?: string | null;
  email?: string | null;
  phone?: string | null;
  brand_name?: string | null;
  brand_tagline?: string | null;
  short_description?: string | null;
  country: string;
  default_language: string;
  timezone: string;
  currency: string;
  status: string;
  verification_status: string;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface BusinessLocation {
  id: string;
  business_id: string;
  organization_id: string;
  name: string;
  code?: string | null;
  branch_type: string;
  country: string;
  state?: string | null;
  city: string;
  postal_code?: string | null;
  address_line1: string;
  timezone: string;
  is_primary: boolean;
  status: string;
  created_at?: string | null;
}

export interface BrandProfile {
  id: string;
  business_id: string;
  logo_light_url?: string | null;
  logo_dark_url?: string | null;
  primary_color?: string | null;
  secondary_color?: string | null;
  accent_color?: string | null;
  font_family_primary?: string | null;
  font_family_secondary?: string | null;
  tagline?: string | null;
  brand_voice_description?: string | null;
  content_guidelines?: string | null;
  visual_style?: string | null;
  ai_generation_preferences?: Record<string, unknown>;
}

export interface VerificationHistoryEntry {
  id: string;
  business_id: string;
  from_status: string;
  to_status: string;
  changed_by_id?: string | null;
  change_reason?: string | null;
  created_at?: string | null;
}

export interface SubscriptionPlanFeature {
  feature_key: string;
  is_enabled: boolean;
  allowance?: number | null;
  period?: string | null;
  is_unlimited: boolean;
}

export interface SubscriptionPlan {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  plan_type: string;
  billing_cycle: string;
  price: string | number;
  currency: string;
  trial_days: number;
  tier_level: number;
  is_active: boolean;
  is_public: boolean;
  features: SubscriptionPlanFeature[];
  limits_payload: Record<string, unknown>;
  created_at?: string | null;
}

export interface FeatureCatalogueItem {
  id: string;
  feature_key: string;
  name: string;
  description?: string | null;
  category: string;
  default_unit: string;
  is_active: boolean;
  created_at?: string | null;
}

export interface Subscription {
  id: string;
  organization_id: string;
  plan_id: string;
  plan_code?: string | null;
  plan_name?: string | null;
  status: string;
  billing_cycle: string;
  currency: string;
  unit_price: string | number;
  trial_start_at?: string | null;
  trial_end_at?: string | null;
  current_period_start: string;
  current_period_end: string;
  cancel_at_period_end: boolean;
  cancelled_at?: string | null;
  grace_period_end_at?: string | null;
  created_at?: string | null;
}

export interface UsageSummaryItem {
  feature_key: string;
  allowance?: number | null;
  is_unlimited: boolean;
  consumed: number;
  reserved: number;
  remaining?: number | null;
  warning_threshold_exceeded: boolean;
}

export interface UsageSummary {
  organization_id: string;
  subscription_id: string;
  period_start: string;
  period_end: string;
  items: UsageSummaryItem[];
}

export interface InvoiceLineItem {
  id: string;
  description: string;
  quantity: number;
  unit_price: string | number;
  total_price: string | number;
  item_type: string;
}

export interface Invoice {
  id: string;
  organization_id: string;
  invoice_number: string;
  status: string;
  currency: string;
  subtotal_amount: string | number;
  tax_amount: string | number;
  tax_rate_percent: string | number;
  discount_amount: string | number;
  total_amount: string | number;
  due_date?: string | null;
  paid_at?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  line_items: InvoiceLineItem[];
  created_at?: string | null;
}

export interface BillingProfile {
  id: string;
  organization_id: string;
  legal_name: string;
  billing_email?: string | null;
  tax_id?: string | null;
  currency: string;
  default_payment_provider: string;
  created_at?: string | null;
}

export interface Coupon {
  id: string;
  code: string;
  discount_type: string;
  discount_value: string | number;
  currency?: string | null;
  max_redemptions?: number | null;
  times_redeemed: number;
  valid_from?: string | null;
  valid_until?: string | null;
  is_active: boolean;
}

export interface DependencyHealth {
  healthy: boolean;
  status: string;
  details?: string | null;
}

export interface HealthResponse {
  status: string;
  environment: string;
  version: string;
  timestamp: string;
  dependencies: Record<string, DependencyHealth>;
}

export interface JobSubmissionResult {
  job_id: string;
  status: string;
  message: string;
}

export interface JobStatusResult {
  job_id: string;
  status: string;
  ready: boolean;
  result?: Record<string, unknown> | null;
}

export interface GBPLocationMapping {
  id: string;
  organization_id: string;
  gbp_location_id: string;
  business_id: string;
  location_id?: string | null;
  sync_direction: string;
  conflict_policy: string;
  auto_sync_enabled: boolean;
  is_active: boolean;
}

export interface GBPLocation {
  id: string;
  organization_id: string;
  connection_id: string;
  gbp_account_id: string;
  google_location_name: string;
  google_v4_location_path?: string | null;
  place_id?: string | null;
  store_code?: string | null;
  title: string;
  primary_phone?: string | null;
  website_uri?: string | null;
  profile_description?: string | null;
  verification_status: string;
  voice_of_merchant_state: string;
  is_verified: boolean;
  is_suspended: boolean;
  can_modify_info: boolean;
  can_reply_reviews: boolean;
  can_publish_posts: boolean;
  has_pending_edits: boolean;
  last_synced_at?: string | null;
  active_mapping?: GBPLocationMapping | null;
}

export interface GBPFieldDiffItem {
  field_key: string;
  label: string;
  socionai_value: unknown;
  gbp_value: unknown;
  has_conflict: boolean;
  is_writable_to_google: boolean;
  restriction_note?: string | null;
}

export interface GBPLocationDiff {
  gbp_location_id: string;
  business_id: string;
  location_id?: string | null;
  is_verified: boolean;
  can_modify_info: boolean;
  diffs: GBPFieldDiffItem[];
  conflict_count: number;
  checked_at: string;
}

export interface GBPReview {
  id: string;
  gbp_location_id: string;
  review_id: string;
  reviewer_display_name?: string | null;
  is_anonymous: boolean;
  star_rating: string;
  numeric_rating: number;
  comment?: string | null;
  review_created_at?: string | null;
  reply_comment?: string | null;
  reply_updated_at?: string | null;
  has_reply: boolean;
  reply_status: string;
}

export interface GBPPost {
  id: string;
  gbp_location_id: string;
  local_post_name?: string | null;
  topic_type: string;
  summary?: string | null;
  call_to_action?: Record<string, unknown> | null;
  scheduled_for?: string | null;
  published_at?: string | null;
  search_url?: string | null;
  state?: string | null;
  status: string;
  failure_message?: string | null;
  created_at: string;
}

export interface GBPSyncLog {
  id: string;
  connection_id: string;
  gbp_location_id?: string | null;
  sync_type: string;
  status: string;
  items_discovered: number;
  items_updated: number;
  conflicts_detected: number;
  error_code?: string | null;
  sanitized_error?: string | null;
  created_at: string;
}

export interface GBPStatusSummary {
  provider_key: string;
  sandbox_mode_active: boolean;
  approved_qpm_limit: number;
  connected_accounts_count: number;
  discovered_locations_count: number;
  verified_locations_count: number;
  mapped_locations_count: number;
  unreplied_reviews_count: number;
  scheduled_posts_count: number;
  connections: Array<{
    id: string;
    display_name: string;
    status: string;
    business_id?: string | null;
    last_sync_success_at?: string | null;
  }>;
  api_limitations: string[];
}

export interface MetaStatusSummary {
  connected: boolean;
  connections_count: number;
  facebook_pages_count: number;
  instagram_accounts_count: number;
  active_mappings_count: number;
  posts_count: number;
  comments_count: number;
  insight_snapshots_count: number;
  sandbox_mode: boolean;
  graph_api_version: string;
  app_review_notice: string;
}

export interface MetaFacebookPage {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  page_id: string;
  page_name: string;
  category?: string | null;
  about?: string | null;
  website?: string | null;
  tasks_json: string[];
  has_create_content_task: boolean;
  has_manage_task: boolean;
  has_moderate_task: boolean;
  has_linked_instagram: boolean;
  linked_ig_user_id?: string | null;
  webhook_subscribed: boolean;
  webhook_fields_json: string[];
  profile_image_url?: string | null;
  followers_count?: number | null;
  last_synced_at?: string | null;
  last_discovered_at: string;
}

export interface MetaInstagramAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  linked_facebook_page_db_id?: string | null;
  ig_user_id: string;
  username: string;
  name?: string | null;
  account_type: string;
  auth_flow_type: string;
  linked_facebook_page_id?: string | null;
  profile_image_url?: string | null;
  biography?: string | null;
  followers_count: number;
  follows_count: number;
  media_count: number;
  daily_publish_quota_total: number;
  daily_publish_quota_used: number;
  webhook_subscribed: boolean;
  last_synced_at?: string | null;
  last_discovered_at: string;
}

export interface MetaBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  platform: string;
  facebook_page_db_id?: string | null;
  instagram_account_db_id?: string | null;
  external_account_id?: string | null;
  integration_mapping_id?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface MetaSocialPostTarget {
  id: string;
  target_platform: string;
  facebook_page_db_id?: string | null;
  instagram_account_db_id?: string | null;
  destination_media_type: string;
  workflow_status: string;
  ig_container_id?: string | null;
  ig_child_container_ids_json: string[];
  ig_container_status: string;
  external_post_id?: string | null;
  permalink?: string | null;
  retry_count: number;
  error_code?: string | null;
  sanitized_error?: string | null;
  published_at?: string | null;
}

export interface MetaSocialPost {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  campaign_label?: string | null;
  title?: string | null;
  caption: string;
  link_url?: string | null;
  media_items_json: Array<Record<string, unknown>>;
  targeting_platforms_json: string[];
  workflow_status: string;
  scheduled_for?: string | null;
  approved_by_user_id?: string | null;
  approved_at?: string | null;
  published_at?: string | null;
  sanitized_error?: string | null;
  created_at: string;
  targets: MetaSocialPostTarget[];
}

export interface MetaComment {
  id: string;
  organization_id: string;
  platform: string;
  facebook_page_db_id?: string | null;
  instagram_account_db_id?: string | null;
  business_id?: string | null;
  location_id?: string | null;
  external_comment_id: string;
  external_post_id: string;
  parent_comment_id?: string | null;
  author_name?: string | null;
  author_username?: string | null;
  message: string;
  is_hidden: boolean;
  is_deleted_remote: boolean;
  reply_status: string;
  replied_message?: string | null;
  replied_at?: string | null;
  moderated_at?: string | null;
  commented_at?: string | null;
}

export interface MetaInsightSnapshot {
  id: string;
  organization_id: string;
  platform: string;
  facebook_page_db_id?: string | null;
  instagram_account_db_id?: string | null;
  business_id?: string | null;
  subject_type: string;
  external_subject_id: string;
  metric_name: string;
  metric_period: string;
  snapshot_date_key: string;
  metric_value: number;
  breakdowns_json: Record<string, unknown>;
  metric_end_time?: string | null;
  captured_at: string;
  api_availability_note?: string | null;
}

// ── LinkedIn Professional & Organization Integration Types ───────────────────

export interface LinkedInStatusSummary {
  connected: boolean;
  connections_count: number;
  member_profiles_count: number;
  organizations_count: number;
  active_mappings_count: number;
  posts_count: number;
  comments_count: number;
  analytics_snapshots_count: number;
  sandbox_mode: boolean;
  api_version: string;
  default_sync_interval_seconds: number;
  app_review_notice: string;
}

export interface LinkedInMemberProfile {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  person_urn: string;
  member_sub: string;
  full_name: string;
  headline?: string | null;
  vanity_name?: string | null;
  email?: string | null;
  profile_image_url?: string | null;
  granted_scopes_json: string[];
  can_publish_member_posts: boolean;
  can_read_member_analytics: boolean;
  last_synced_at?: string | null;
  last_discovered_at: string;
}

export interface LinkedInOrganization {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  organization_urn: string;
  linkedin_org_id: string;
  localized_name: string;
  vanity_name?: string | null;
  website_url?: string | null;
  logo_url?: string | null;
  acl_roles_json: string[];
  acl_state: string;
  can_publish_org_posts: boolean;
  can_moderate_org_comments: boolean;
  can_read_org_analytics: boolean;
  followers_count?: number | null;
  sync_interval_seconds: number;
  webhook_subscribed: boolean;
  api_tier: string;
  last_synced_at?: string | null;
  last_discovered_at: string;
}

export interface LinkedInBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  target_type: string;
  linkedin_organization_db_id?: string | null;
  linkedin_member_profile_db_id?: string | null;
  integration_mapping_id?: string | null;
  is_active: boolean;
  is_default_for_publishing: boolean;
  created_at: string;
}

export interface LinkedInPost {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  target_type: string;
  author_urn: string;
  linkedin_organization_db_id?: string | null;
  linkedin_member_profile_db_id?: string | null;
  content_format: string;
  commentary: string;
  visibility: string;
  article_url?: string | null;
  article_title?: string | null;
  article_description?: string | null;
  media_items_json: Array<Record<string, unknown>>;
  poll_options_json: Record<string, unknown>;
  uploaded_asset_urns_json: string[];
  workflow_status: string;
  scheduled_for?: string | null;
  external_post_urn?: string | null;
  permalink?: string | null;
  retry_count: number;
  error_code?: string | null;
  sanitized_error?: string | null;
  approved_by_user_id?: string | null;
  approved_at?: string | null;
  published_at?: string | null;
  created_at: string;
}

export interface LinkedInComment {
  id: string;
  organization_id: string;
  linkedin_organization_db_id?: string | null;
  linkedin_post_db_id?: string | null;
  target_post_urn: string;
  external_comment_urn: string;
  parent_comment_urn?: string | null;
  actor_urn?: string | null;
  author_name: string;
  message_text: string;
  likes_count: number;
  reactions_summary_json: Record<string, unknown>;
  moderation_status: string;
  replied_text?: string | null;
  replied_at?: string | null;
  replied_by_user_id?: string | null;
  comment_created_at: string;
}

export interface LinkedInAnalyticsSnapshot {
  id: string;
  organization_id: string;
  target_type: string;
  linkedin_organization_db_id?: string | null;
  linkedin_member_profile_db_id?: string | null;
  target_urn: string;
  post_urn?: string | null;
  metric_scope: string;
  period_type: string;
  period_start: string;
  period_end: string;
  impressions: number;
  unique_impressions: number;
  clicks: number;
  likes: number;
  comments_count: number;
  shares: number;
  engagement_rate: number;
  followers_total: number;
  followers_gained: number;
  page_views: number;
  unique_visitors: number;
  demographics_json: Record<string, unknown>;
  captured_at: string;
}

// ── X (Twitter) API v2 Integration Types ──────────────────────────────────────

export interface XStatusSummary {
  connected: boolean;
  connections_count: number;
  accounts_count: number;
  byok_connections_count: number;
  active_mappings_count: number;
  posts_count: number;
  mentions_count: number;
  search_monitors_count: number;
  analytics_snapshots_count: number;
  sandbox_mode: boolean;
  api_base_url: string;
  default_sync_interval_seconds: number;
  webhooks_enabled: boolean;
  tier_policy_notice: string;
}

export interface XByokConfigResult {
  connection_id: string;
  credential_source: string;
  uses_byok: boolean;
  byok_client_id?: string | null;
  has_byok_client_secret: boolean;
  api_tier: string;
}

export interface XAccount {
  id: string;
  organization_id: string;
  connection_id: string;
  external_account_id?: string | null;
  x_user_id: string;
  username: string;
  name: string;
  description?: string | null;
  profile_image_url?: string | null;
  verified: boolean;
  verified_type: string;
  is_premium: boolean;
  api_tier: string;
  uses_byok: boolean;
  sync_interval_seconds: number;
  webhooks_enabled: boolean;
  followers_count: number;
  following_count: number;
  tweet_count: number;
  listed_count: number;
  granted_scopes_json: string[];
  last_synced_at?: string | null;
  next_sync_at?: string | null;
  last_discovered_at: string;
}

export interface XBusinessMapping {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  x_account_db_id: string;
  integration_mapping_id?: string | null;
  is_active: boolean;
  is_default_for_publishing: boolean;
  created_at: string;
}

export interface XThreadSegment {
  id: string;
  segment_index: number;
  text: string;
  char_count: number;
  media_ids_json: string[];
  in_reply_to_tweet_id?: string | null;
  external_tweet_id?: string | null;
  status: string;
  published_at?: string | null;
  sanitized_error?: string | null;
}

export interface XPost {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  x_account_db_id: string;
  post_type: string;
  text?: string | null;
  char_count: number;
  reply_settings?: string | null;
  in_reply_to_tweet_id?: string | null;
  quote_tweet_id?: string | null;
  media_ids_json: string[];
  status: string;
  scheduled_at?: string | null;
  published_at?: string | null;
  deleted_upstream_at?: string | null;
  external_tweet_id?: string | null;
  conversation_id?: string | null;
  attempt_count: number;
  sanitized_error?: string | null;
  thread_segments: XThreadSegment[];
  created_at: string;
  updated_at: string;
}

export interface XMentionItem {
  id: string;
  organization_id: string;
  x_account_db_id: string;
  external_tweet_id: string;
  conversation_id?: string | null;
  in_reply_to_tweet_id?: string | null;
  item_type: string;
  author_x_user_id: string;
  author_username: string;
  author_name?: string | null;
  text: string;
  tweet_created_at?: string | null;
  moderation_status: string;
  reply_external_tweet_id?: string | null;
  reply_text?: string | null;
  replied_at?: string | null;
  liked_by_account: boolean;
  reposted_by_account: boolean;
  public_metrics_json: Record<string, unknown>;
  created_at: string;
}

export interface XSearchMonitor {
  id: string;
  organization_id: string;
  x_account_db_id: string;
  business_id?: string | null;
  label: string;
  query_string: string;
  is_active: boolean;
  since_id?: string | null;
  max_results_per_run: number;
  daily_read_budget: number;
  reads_consumed_today: number;
  last_executed_at?: string | null;
  last_results_count: number;
  recent_results_json: Array<Record<string, unknown>>;
  created_at: string;
}

export interface XAnalyticsSnapshot {
  id: string;
  organization_id: string;
  x_account_db_id: string;
  x_post_db_id?: string | null;
  snapshot_scope: string;
  external_tweet_id?: string | null;
  period_start: string;
  period_end: string;
  followers_count: number;
  following_count: number;
  tweet_count: number;
  listed_count: number;
  impressions: number;
  likes: number;
  replies: number;
  reposts: number;
  quotes: number;
  bookmarks: number;
  url_link_clicks: number;
  user_profile_clicks: number;
  includes_non_public_metrics: boolean;
  non_public_window_expired: boolean;
  metrics_json: Record<string, unknown>;
  created_at: string;
}

export * from "./common";
export * from "./channels_22_26";
export * from "./ai_publishing";
export * from "./approvals_inbox";
export * from "./campaigns";
export * from "./platform_ops";

/** Protected OAuth completion body; server validates and consumes the state once. */
export interface OAuthCallbackRequestDTO {
  state: string;
  code?: string | null;
  error?: string | null;
  error_description?: string | null;
  redirect_uri?: string | null;
}

/** Tenant-scoped marketing automation contracts; capabilities authorize UI actions. */
export type AutomationNodeType = "TRIGGER" | "CONDITION" | "ACTION" | "DELAY" | "APPROVAL" | "COMPLETE" | "FAIL";
export interface AutomationNodeDTO {
  id: string;
  type: AutomationNodeType;
  label: string;
  config: Record<string, unknown>;
  next?: string;
  on_true?: string;
  on_false?: string;
  on_failure?: string;
}
export interface AutomationGraphDTO { trigger: string; nodes: AutomationNodeDTO[] }
export interface AutomationCapabilityDTO { key: string; label: string; available: boolean; reason?: string | null }
export interface AutomationCapabilitiesDTO {
  triggers: AutomationCapabilityDTO[];
  actions: AutomationCapabilityDTO[];
  permissions: { view: boolean; manage: boolean; execute: boolean };
  limits: { max_nodes: number; max_attempts: number; workflows?: number; runs_per_day?: number; concurrent_runs?: number };
}
export interface AutomationWorkflowDTO {
  id: string;
  business_id: string;
  name: string;
  description: string;
  status: "DRAFT" | "ACTIVE" | "PAUSED" | "ARCHIVED";
  revision: number;
  active_revision: number | null;
  draft_graph: AutomationGraphDTO;
  owner_user_id: string;
  created_at: string;
  updated_at: string;
}
export interface AutomationRunDTO {
  id: string;
  workflow_id: string;
  status: string;
  cursor: string | null;
  started_at: string | null;
  completed_at: string | null;
  error_code: string | null;
  retry_count: number;
  created_at: string;
  workflow_revision?: number;
}
export interface AutomationRunStepDTO {
  node_id: string;
  node_label?: string;
  node_type: AutomationNodeType;
  status: string;
  attempts: number;
  error_code: string | null;
  output: unknown;
  started_at: string | null;
  completed_at: string | null;
}
export interface AutomationRunDetailDTO { run: AutomationRunDTO; steps: AutomationRunStepDTO[] }
export interface AutomationDashboardDTO {
  workflows: number;
  total_runs: number;
  active_workflows: number;
  failed_runs: number;
  pending_approvals: number;
  completed_runs: number;
  recent_runs: AutomationRunDTO[];
}
/** Platform operations receive aggregate counts, without tenant execution records. */
export interface AutomationAdminOverviewDTO {
  workflows: number;
  total_runs: number;
  active_workflows: number;
  failed_runs: number;
  pending_approvals: number;
  completed_runs: number;
  queued_runs: number;
  organizations_scanned: number;
  partial: boolean;
}
export interface SopProcedureStepDTO {
  id: string;
  procedure_id: string;
  step_order: number;
  title: string;
  description: string;
}
export interface SopProcedureDTO {
  id: string;
  business_id: string;
  name: string;
  description: string;
  category: string;
  status: string;
  created_at: string | null;
  steps: SopProcedureStepDTO[];
}
export interface SopTaskFeedbackDTO {
  id: string;
  business_id: string;
  procedure_id: string;
  step_id: string | null;
  employee_name: string;
  feedback_text: string;
  processed: boolean;
  processed_at: string | null;
  created_at: string | null;
}
export interface SopImprovementSuggestionDTO {
  id: string;
  business_id: string;
  procedure_id: string;
  target_step_id: string | null;
  feedback_id: string | null;
  action_type: "UPDATE" | "SPLIT" | "MERGE" | "APPEND";
  proposed_title: string;
  proposed_description: string;
  rationale: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "APPLIED";
  reviewed_at: string | null;
  applied_at: string | null;
  created_at: string | null;
}
export interface SopBaserowConnectionDTO {
  id: string;
  business_id: string;
  base_url: string;
  api_token_hint: string;
  procedures_table_id: string | null;
  steps_table_id: string | null;
  tasks_table_id: string | null;
  suggestions_table_id: string | null;
  is_enabled: boolean;
  last_synced_at: string | null;
}

export * from "./analytics";
export * from "./crm";
export * from "./seo";
export * from "./creative_studio";
export * from "./setup";
export * from "./customerExperience";
