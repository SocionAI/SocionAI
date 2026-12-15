export interface PlatformServiceConnectionFieldMeta {
  key: string;
  label: string;
  placeholder?: string;
  kind: "text" | "url" | "number" | "boolean";
}

export interface PlatformServiceConnectionDTO {
  service_key: string;
  display_name: string;
  category: "OAUTH_APP" | "CALENDAR" | "EMAIL" | "BILLING" | "WEBHOOK" | string;
  description: string;
  mode: "SANDBOX" | "LIVE" | string;
  is_enabled: boolean;
  config_json: Record<string, unknown>;
  fields: PlatformServiceConnectionFieldMeta[];
  primary_secret_label?: string | null;
  secondary_secret_label?: string | null;
  has_primary_secret: boolean;
  primary_secret_hint?: string | null;
  has_secondary_secret: boolean;
  secondary_secret_hint?: string | null;
  env_configured: boolean;
  vault_configured: boolean;
  effective_source: "ENV" | "VAULT" | "SANDBOX_FALLBACK" | "UNCONFIGURED" | string;
  callback_url_hint?: string | null;
  last_tested_at?: string | null;
  last_test_status?: string | null;
  last_test_message?: string | null;
}

export interface PlatformServiceConnectionUpdateDTO {
  mode?: "SANDBOX" | "LIVE";
  is_enabled?: boolean;
  config_json?: Record<string, unknown>;
  primary_secret?: string | null;
  secondary_secret?: string | null;
  clear_primary_secret?: boolean;
  clear_secondary_secret?: boolean;
}

export interface PlatformServiceTestResultDTO {
  service_key: string;
  status: "PASSED" | "SANDBOX_READY" | "WARNING" | "FAILED" | string;
  message: string;
  checked_at: string;
}

export interface SetupReadinessStepDTO {
  step_key: string;
  title: string;
  category: "WORKSPACE" | "CHANNELS" | "CRM" | "GROWTH" | "AI" | string;
  status: "READY" | "SANDBOX" | "ACTION_REQUIRED" | "OPTIONAL" | string;
  summary: string;
  target_tab: string;
  target_subtab?: string | null;
}

export interface WorkspaceSetupReadinessDTO {
  organization_id: string;
  environment_tier: string;
  sandbox_mode: boolean;
  email_verified: boolean;
  businesses_count: number;
  locations_count: number;
  subscription_status: string;
  connected_providers_count: number;
  total_providers_count: number;
  x_byok_configured: boolean;
  whatsapp_connected: boolean;
  whatsapp_approved_templates: number;
  crm_meta_lead_ads_ready: boolean;
  crm_google_calendar_status: string;
  seo_backlinks_configured: boolean;
  ai_active_providers_count: number;
  callback_url: string;
  steps: SetupReadinessStepDTO[];
}
