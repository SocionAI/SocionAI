export type AccountLifecycleStatus =
  | "REGISTERED"
  | "EMAIL_VERIFICATION_PENDING"
  | "MOBILE_VERIFICATION_PENDING"
  | "VERIFICATION_COMPLETED"
  | "APPROVAL_PENDING"
  | "APPROVED"
  | "ROLE_ASSIGNED"
  | "ACTIVE"
  | "SUSPENDED"
  | "REJECTED"
  | "DEACTIVATED";

export interface VerificationPolicyConfig {
  persona: "CUSTOMER" | "PARTNER" | "ADMIN";
  require_email_verification: boolean;
  require_mobile_verification: boolean;
  require_mobile_before_trial: boolean;
  require_mfa: boolean;
  require_admin_approval: boolean;
  otp_expiry_minutes: number;
  otp_resend_cooldown_seconds: number;
  otp_max_attempts: number;
  otp_max_sends_per_window: number;
  otp_window_minutes: number;
}

export interface VerificationStatusSummary {
  user_id: string;
  persona: string;
  account_status: AccountLifecycleStatus;
  email: string;
  email_verified: boolean;
  email_verified_at?: string | null;
  phone_masked?: string | null;
  mobile_verified: boolean;
  phone_verified_at?: string | null;
  mfa_enabled: boolean;
  policy: VerificationPolicyConfig;
  approval_status?: string | null;
  approval_requested_role?: string | null;
  approval_review_notes?: string | null;
  missing_steps: string[];
  is_ready_for_trial_and_checkout: boolean;
}

export interface AccountApprovalRequestItem {
  id: string;
  user_id: string;
  user_email: string;
  user_full_name: string;
  user_account_status: string;
  email_verified: boolean;
  mobile_verified: boolean;
  organization_id?: string | null;
  requested_persona: string;
  requested_role: string;
  approved_role?: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  submitted_at?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  review_notes?: string | null;
}

export interface RoleAssignmentAuditItem {
  id: string;
  target_user_id: string;
  organization_id?: string | null;
  scope: "tenant" | "platform";
  previous_role?: string | null;
  new_role?: string | null;
  previous_status?: string | null;
  new_status: string;
  assigned_by?: string | null;
  approved_by?: string | null;
  reason?: string | null;
  assigned_at?: string | null;
}

export interface PaymentMethodCapability {
  method_code: string;
  label: string;
  available: boolean;
  supports_recurring: boolean;
  is_sandbox: boolean;
  reason?: string | null;
}

export interface EmiOption {
  plan_ref: string;
  issuer_name: string;
  tenure_months: number;
  monthly_installment_amount: string;
  interest_rate_percent: string;
  total_interest_amount: string;
  processing_fee: string;
  tax_amount: string;
  total_payable_amount: string;
  currency: string;
  is_no_cost_emi: boolean;
  supports_recurring: boolean;
  is_sandbox: boolean;
}

export interface CheckoutPreviewResponse {
  plan_code: string;
  plan_name: string;
  currency: string;
  billing_cycle: string;
  duration_months: number;
  original_price: string;
  promo_eligible: boolean;
  promo_code?: string | null;
  promo_discount_percent: string;
  discount_amount: string;
  promo_block_reasons: string[];
  first_month_subtotal: string;
  tax_rate_percent: string;
  tax_amount: string;
  first_month_payable_amount: string;
  subsequent_monthly_price: string;
  subsequent_tax_amount: string;
  recurring_payment_amount: string;
  trial_eligible: boolean;
  trial_duration_days: number;
  trial_block_reasons: string[];
  trial_rule_summary: string;
  projected_trial_start_at?: string | null;
  projected_trial_end_at?: string | null;
  next_billing_date: string;
  renewal_terms: string;
  payment_methods: PaymentMethodCapability[];
  emi_options: EmiOption[];
}

export interface PaymentMandate {
  id: string;
  subscription_id?: string | null;
  payment_provider: string;
  method_type: string;
  provider_mandate_ref?: string | null;
  masked_instrument?: string | null;
  authorized_max_amount: string;
  currency: string;
  frequency: string;
  status: "PENDING" | "ACTIVE" | "FAILED" | "EXPIRED" | "CANCELLED" | "REVOKED";
  next_debit_date?: string | null;
  activated_at?: string | null;
  revoked_at?: string | null;
  failure_reason?: string | null;
}

export interface SubscriptionBillingCycleItem {
  id: string;
  subscription_id: string;
  cycle_number: number;
  period_start: string;
  period_end: string;
  trial_window_start?: string | null;
  trial_window_end?: string | null;
  base_amount: string;
  discount_percent: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  currency: string;
  is_intro_discounted: boolean;
  payment_mode: string;
  status: string;
  paid_at?: string | null;
}

export interface BillingPolicyConfig {
  trial_duration_days: number;
  min_trial_subscription_months: number;
  intro_promo_enabled: boolean;
  intro_promo_code: string;
  intro_discount_percent: string;
  intro_promo_valid_from?: string | null;
  intro_promo_valid_until?: string | null;
  tax_rates_by_country: Record<string, number>;
  renewal_reminder_days: number[];
  dunning_retry_schedule_hours: number[];
  grace_period_days: number;
  enabled_payment_methods: string[];
  emi_enabled: boolean;
  provider_flags: Record<string, boolean>;
}

export interface MobileOtpSendResult {
  already_verified: boolean;
  challenge_id?: string | null;
  expires_in_seconds: number;
  cooldown_seconds: number;
  delivery_status: string;
  masked_phone: string;
}
