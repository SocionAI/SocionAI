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
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  is_platform_admin: boolean;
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
  damco_value: unknown;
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
