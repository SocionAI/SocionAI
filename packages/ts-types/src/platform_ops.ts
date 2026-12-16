// Prompt 31: Environment Management, Release Governance, Control Center & Dashboards DTOs

export type TopBannerMode = "environment" | "notification" | "coupon";
export type TopBannerTone = "brand" | "warning" | "info" | "dark";

export interface TopBannerConfigDTO {
  banner_enabled: boolean;
  banner_mode: TopBannerMode;
  banner_tone: TopBannerTone;
  banner_badge?: string | null;
  banner_message?: string | null;
  banner_coupon_code?: string | null;
  banner_cta_label?: string | null;
  banner_cta_href?: string | null;
  banner_animated: boolean;
}

export interface PublicEnvironmentBannerDTO {
  environment: string;
  environment_tier: string;
  app_name: string;
  app_version: string;
  commit_sha: string;
  release_id?: string | null;
  release_channel: string;
  sandbox_mode: boolean;
  debug_mode: boolean;
  feature_flags: Record<string, boolean>;
  banner?: TopBannerConfigDTO | null;
}

export interface PlatformEnvironmentDTO {
  id: string;
  env_key: "DEV" | "QA" | "PROD" | string;
  environment_mode: string;
  display_name: string;
  branch_name: string;
  api_base_url: string;
  admin_portal_url: string;
  customer_portal_url: string;
  mobile_channel: string;
  db_identifier: string;
  redis_identifier: string;
  storage_bucket: string;
  sandbox_mode_enabled: boolean;
  debug_enabled: boolean;
  requires_manual_approval: boolean;
  is_deployment_locked: boolean;
  current_release_id?: string | null;
  current_version?: string | null;
  current_commit_sha?: string | null;
  last_deployed_at?: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface PlatformReleaseDTO {
  id: string;
  release_tag: string;
  version: string;
  commit_sha: string;
  branch_name: string;
  source_env: string;
  target_env: string;
  title: string;
  release_notes?: string | null;
  changed_files_json: string[];
  impacted_modules_json: string[];
  impacted_apps_json: string[];
  migration_revisions_json: string[];
  requires_migration: boolean;
  has_destructive_migration_risk: boolean;
  risk_level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  required_test_suites_json: string[];
  deployment_strategy: string;
  rollback_plan: string;
  impact_summary: string;
  status: string;
  created_by_user_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReleaseApprovalDTO {
  id: string;
  promotion_request_id: string;
  release_id: string;
  target_env: string;
  approver_user_id?: string | null;
  approver_role: string;
  decision: string;
  comment?: string | null;
  checklist_json: Record<string, boolean>;
  created_at: string;
}

export interface ReleasePromotionRequestDTO {
  id: string;
  release_id: string;
  from_env: string;
  to_env: string;
  status: string;
  requested_by_user_id?: string | null;
  request_notes?: string | null;
  change_ticket_ref?: string | null;
  requires_dual_approval: boolean;
  backup_verified_before_deploy: boolean;
  test_gate_passed: boolean;
  test_run_ids_json: string[];
  reviewed_by_user_id?: string | null;
  reviewed_at?: string | null;
  review_decision_notes?: string | null;
  executed_at?: string | null;
  created_at: string;
  approvals: ReleaseApprovalDTO[];
}

export interface PlatformDeploymentDTO {
  id: string;
  environment_key: string;
  release_id: string;
  promotion_request_id?: string | null;
  deployment_type: string;
  status: string;
  commit_sha: string;
  triggered_by_user_id?: string | null;
  trigger_source: string;
  pre_deploy_backup_id?: string | null;
  rollback_from_deployment_id?: string | null;
  steps_log_json: Array<Record<string, unknown>>;
  external_run_url?: string | null;
  started_at: string;
  completed_at?: string | null;
  error_message?: string | null;
  created_at: string;
}

export interface PlatformBackupRecordDTO {
  id: string;
  environment_key: string;
  backup_label: string;
  backup_type: string;
  storage_location: string;
  file_size_bytes: number;
  checksum_sha256?: string | null;
  alembic_revision?: string | null;
  status: string;
  verified_at?: string | null;
  restored_at?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface PlatformTestSuiteCatalogDTO {
  suite_key: string;
  display_name: string;
  layer: string;
  command: string;
  blocks_qa: boolean;
  blocks_prod: boolean;
}

export interface PlatformTestRunDTO {
  id: string;
  environment_key: string;
  release_id?: string | null;
  suite_key: string;
  trigger_type: string;
  status: string;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  skipped_tests: number;
  duration_seconds: number;
  commit_sha: string;
  report_path?: string | null;
  summary_json: Record<string, unknown>;
  completed_at?: string | null;
  created_at: string;
}

export interface PlatformMonitoringAlertDTO {
  id: string;
  environment_key: string;
  category: string;
  severity: string;
  title: string;
  details_json: Record<string, unknown>;
  status: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface PlatformFeatureFlagDTO {
  id: string;
  flag_key: string;
  environment_key: string;
  display_name: string;
  description?: string | null;
  is_enabled: boolean;
  rollout_percentage: number;
  config_json: Record<string, unknown>;
  updated_at: string;
}

export interface SupportTicketDTO {
  id: string;
  organization_id: string;
  ticket_number: string;
  environment_key: string;
  subject: string;
  category: string;
  priority: string;
  status: string;
  description: string;
  diagnostics_snapshot_json: Record<string, unknown>;
  resolution_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlatformAdminOverviewDTO {
  environment: string;
  environment_tier: string;
  app_version: string;
  commit_sha: string;
  sandbox_mode: boolean;
  users: {
    total_users: number;
    active_users: number;
    platform_admins: number;
  };
  tenancy: {
    total_organizations: number;
    active_organizations: number;
    agency_organizations: number;
    active_agency_client_links: number;
  };
  businesses: {
    total_businesses: number;
    total_branches: number;
    pending_verifications: number;
  };
  billing: {
    active_plans: number;
    subscriptions_total: number;
    subscriptions_active: number;
    subscriptions_trialing: number;
    subscriptions_past_due: number;
    subscriptions_cancelled: number;
    revenue_by_currency: Record<string, { total_amount: string; paid_invoices: number }>;
  };
  integrations: {
    total_providers: number;
    total_connections: number;
    connected_connections: number;
    attention_connections: number;
    failed_webhook_events: number;
  };
  content_and_engagement: {
    publishing: Record<string, unknown>;
    approvals: Record<string, unknown>;
    inbox: Record<string, unknown>;
  };
  ai_totals: {
    total_requests: number;
    total_tokens: number;
    total_images: number;
    total_video_seconds: number;
  };
  release_governance: {
    pending_promotions: number;
    open_alerts: number;
    environments: Array<{
      env_key: string;
      current_version?: string | null;
      current_commit_sha?: string | null;
      sandbox_mode_enabled: boolean;
      is_deployment_locked: boolean;
      last_deployed_at?: string | null;
    }>;
  };
}

export interface PlatformUserDirectoryDTO {
  total_users: number;
  active_users: number;
  platform_admins: number;
  items: Array<{
    id: string;
    email: string;
    full_name: string;
    is_active: boolean;
    is_verified: boolean;
    is_platform_admin: boolean;
    platform_role?: string | null;
    created_at?: string | null;
    organizations_count: number;
  }>;
}

export interface ConnectionsOverviewDTO {
  organization_id: string;
  sandbox_mode: boolean;
  summary: {
    total_providers: number;
    connected_accounts_count: number;
    healthy_connections_count: number;
    expiring_soon_count: number;
    attention_required_count: number;
  };
  providers: Array<{
    provider_id: string;
    provider_key: string;
    name: string;
    category: string;
    description: string;
    auth_mechanism: string;
    api_version: string;
    webhook_supported: boolean;
    webhook_mode: string;
    supports_pkce: boolean;
    supported_capabilities: string[];
    unsupported_capabilities: string[];
    connections: Array<{
      id: string;
      business_id?: string | null;
      location_id?: string | null;
      display_label: string;
      status: string;
      health_status: string;
      token_expires_at?: string | null;
      last_health_check_at?: string | null;
      last_sync_success_at?: string | null;
      sanitized_last_error?: string | null;
      credential_source: string;
      external_accounts: Array<{
        id: string;
        provider_account_id: string;
        display_name: string;
        account_name: string;
        account_type: string;
        connection_status: string;
        granted_scopes: string[];
        available_capabilities: string[];
        mappings: Array<{
          mapping_id: string;
          business_id: string;
          business_name: string;
          location_id?: string | null;
          location_name?: string | null;
        }>;
      }>;
    }>;
  }>;
}

export interface CustomerDashboardSummaryDTO {
  organization: {
    id: string;
    name: string;
    org_type: string;
    status: string;
    role: string;
  };
  businesses_count: number;
  businesses: Array<{
    id: string;
    name: string;
    status: string;
    verification_status: string;
  }>;
  connections_summary: ConnectionsOverviewDTO["summary"];
  publishing: {
    scheduled_count: number;
    published_count: number;
    failed_count: number;
    pending_approval_count: number;
    upcoming_schedules: Array<{
      id: string;
      title: string;
      status: string;
      scheduled_at_utc?: string | null;
      timezone_name: string;
    }>;
    recent_failures: Array<{
      id: string;
      provider_key: string;
      status: string;
      last_error?: string | null;
      updated_at?: string | null;
    }>;
  };
  approvals: {
    my_pending_tasks: number;
    org_in_review: number;
  };
  inbox: {
    open_conversations: number;
    unread_messages: number;
    sla_breached: number;
    urgent_items: Array<{
      id: string;
      platform: string;
      interaction_type: string;
      subject: string;
      priority: string;
      sla_breached: boolean;
      unread_count: number;
      status: string;
    }>;
  };
  ai_usage: {
    total_requests: number;
    total_tokens: number;
    total_images: number;
  };
  subscription: {
    has_active_subscription: boolean;
    status: string;
    plan_name?: string | null;
    usage_items_count: number;
  };
}

export interface AgencyDashboardSummaryDTO {
  is_agency_org: boolean;
  organization_id: string;
  organization_name: string;
  clients: Array<{
    relationship_id: string;
    client_org_id: string;
    client_org_name: string;
    relationship_status: string;
    granted_permissions: string[];
    restricted_business_ids: string[];
  }>;
  portfolio_totals: {
    total_clients: number;
    active_clients?: number;
  };
}

// ── Prompt 38: Enterprise Admin, Monitoring, Incidents, Security, Support & DR ──

export interface ServiceProbeDTO {
  service_key: string;
  service_name: string;
  environment_key: string;
  status: "HEALTHY" | "DEGRADED" | "UNHEALTHY" | "UNAVAILABLE" | string;
  available: boolean;
  response_time_ms?: number | null;
  error_rate_pct?: number | null;
  restart_count?: number | null;
  cpu_pct?: number | null;
  memory_mb?: number | null;
  queue_depth?: number | null;
  details: string;
  checked_at: string;
}

export interface EnterpriseControlCenterDTO extends PlatformAdminOverviewDTO {
  platform_overview: {
    total_organizations: number;
    active_organizations: number;
    registered_agencies: number;
    active_users: number;
    active_subscriptions: number;
    connected_social_accounts: number;
    active_campaigns: number;
    active_integrations: number;
    ai_usage_tokens: number;
    storage_consumption: {
      available: boolean;
      bytes?: number | null;
      reason?: string;
    };
  };
  system_health: ServiceProbeDTO[];
  operational_activity: {
    environment_key: string;
    recent_deployments: Array<{
      id: string;
      environment_key: string;
      status: string;
      commit_sha: string;
      started_at: string;
    }>;
    failed_background_jobs: number;
    failed_integrations: number;
    security_alerts: number;
    open_incidents: number;
    open_support_tickets: number;
    latest_backup?: {
      id: string;
      status: string;
      environment_key: string;
      created_at: string;
    } | null;
    system_errors_in_buffer: number;
  };
}

export interface InfrastructureTelemetryDTO {
  environment_key: string;
  collected_at: string;
  cpu: { available: boolean; reason?: string };
  memory: { available: boolean; reason?: string };
  disk: {
    available: boolean;
    total_gb?: number;
    used_gb?: number;
    free_gb?: number;
    used_pct?: number;
    reason?: string;
  };
  database: {
    available: boolean;
    active_connections?: number;
    database_size_mb?: number;
    reason?: string;
  };
  redis: {
    available: boolean;
    used_memory_mb?: number;
    used_memory_human?: string;
    queue_depths?: Record<string, number>;
    reason?: string;
  };
  worker_utilization: {
    available: boolean;
    reason?: string;
    tracked_recent_jobs: number;
  };
}

export interface ApmSummaryDTO {
  window_minutes: number;
  request_volume: number;
  error_count: number;
  error_rate_pct: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  slow_endpoints: Array<{
    endpoint: string;
    requests: number;
    errors: number;
    avg_ms: number;
    max_ms: number;
  }>;
  recent_samples: Array<{
    environment_key: string;
    application: string;
    service_key: string;
    endpoint: string;
    http_method?: string | null;
    status_code?: number | null;
    error_category?: string | null;
    duration_ms: number;
    recorded_at: string;
  }>;
}

export interface OperationalLogDTO {
  id?: string | null;
  environment_key: string;
  log_category: string;
  severity: string;
  service_key: string;
  correlation_id?: string | null;
  request_id?: string | null;
  error_group_key?: string | null;
  message: string;
  context_json: Record<string, unknown>;
  recorded_at: string;
}

export interface OperationalLogQueryResultDTO {
  items: OperationalLogDTO[];
  error_groups: Array<{
    error_group_key: string;
    service_key: string;
    sample_message: string;
    count: number;
  }>;
}

export interface PlatformIncidentUpdateDTO {
  id: string;
  incident_id: string;
  actor_user_id?: string | null;
  update_type: string;
  status_snapshot: string;
  body: string;
  is_internal: boolean;
  created_at: string;
}

export interface PlatformIncidentDTO {
  id: string;
  incident_number: string;
  environment_key: string;
  title: string;
  category: string;
  severity: string;
  priority: string;
  status: string;
  affected_services_json: string[];
  dedup_key?: string | null;
  owner_user_id?: string | null;
  assigned_to_user_id?: string | null;
  source_alert_id?: string | null;
  summary: string;
  root_cause_analysis?: string | null;
  resolution_notes?: string | null;
  post_incident_report?: string | null;
  is_customer_visible: boolean;
  customer_summary?: string | null;
  detected_at: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  closed_at?: string | null;
  created_at: string;
  updated_at: string;
  updates: PlatformIncidentUpdateDTO[];
}

export interface PlatformAlertRuleDTO {
  id: string;
  environment_key: string;
  rule_key: string;
  name: string;
  category: string;
  condition_type: string;
  threshold_value: number;
  window_seconds: number;
  severity: string;
  cooldown_seconds: number;
  channels_json: string[];
  escalation_minutes: number;
  is_enabled: boolean;
  updated_at: string;
}

export interface BackgroundJobItemDTO {
  id?: string | null;
  task_id: string;
  task_name: string;
  queue_name: string;
  environment_key: string;
  status: string;
  organization_id?: string | null;
  module_name: string;
  retry_count: number;
  duration_ms?: number | null;
  error_summary?: string | null;
  queued_at: string;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface BackgroundJobsDashboardDTO {
  jobs: BackgroundJobItemDTO[];
  scheduled_jobs: Array<{
    schedule_key: string;
    task_name: string;
    interval_seconds: number;
  }>;
}

export interface IntegrationHealthDashboardDTO {
  social_and_marketing_providers: {
    total_providers: number;
    total_connections: number;
    connected_connections: number;
    attention_connections: number;
    failed_webhook_events: number;
    providers: Array<{
      provider_key: string;
      name: string;
      category: string;
      total_connections: number;
      connected_connections: number;
      attention_connections: number;
    }>;
  };
  ai_providers: Array<Record<string, unknown>>;
  email_provider: {
    provider: string;
    total_deliveries: number;
    failed_deliveries: number;
    quota_status: string;
  };
  quota_disclaimer: string;
}

export interface PlatformSecurityEventDTO {
  id: string;
  environment_key: string;
  event_type: string;
  severity: string;
  actor_user_id?: string | null;
  target_user_id?: string | null;
  organization_id?: string | null;
  ip_address?: string | null;
  details_json: Record<string, unknown>;
  related_incident_id?: string | null;
  recorded_at: string;
}

export interface UrlThreatRedirectHopDTO {
  hop: number;
  url: string;
  status_code?: number | null;
  ssrf_blocked?: boolean;
  location?: string | null;
  reason?: string | null;
}

export interface UrlThreatAnalysisDTO {
  id: string;
  environment_key: string;
  organization_id?: string | null;
  submitted_url: string;
  normalized_url: string;
  final_url?: string | null;
  source_channel: string;
  engine_mode: string;
  engine_used: string;
  verdict: "SAFE" | "SUSPICIOUS" | "PHISHING" | "MALWARE" | string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  risk_score: number;
  ai_summary: string;
  redirect_chain_json: UrlThreatRedirectHopDTO[];
  iocs_json: {
    domains?: string[];
    resolved_ips?: string[];
    host?: string;
    root_domain?: string;
    indicators?: string[];
  };
  notified_channels_json: string[];
  status: string;
  security_event_id?: string | null;
  related_incident_id?: string | null;
  created_by_user_id?: string | null;
  created_at: string;
}

export interface ConsolidatedAuditRecordDTO {
  id: string;
  source: string;
  environment_key: string;
  organization_id?: string | null;
  actor_user_id?: string | null;
  actor_role?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface SupportCommentDTO {
  id: string;
  organization_id: string;
  ticket_id: string;
  author_user_id?: string | null;
  author_role: string;
  is_internal: boolean;
  body: string;
  created_at: string;
}

export interface PlatformSlaPolicyDTO {
  id: string;
  policy_key: string;
  name: string;
  priority: string;
  first_response_minutes: number;
  resolution_minutes: number;
  business_hours_only: boolean;
  business_start_hour: number;
  business_end_hour: number;
  timezone: string;
  holidays_json: string[];
  is_active: boolean;
  updated_at: string;
}

export interface SlaAnalyticsDTO {
  total_tickets: number;
  overdue_tickets: number;
  sla_unknown_or_unmeasured: number;
  avg_first_response_minutes?: number | null;
  avg_resolution_minutes?: number | null;
  escalation_rate_pct: number;
  reopened_tickets: number;
  avg_satisfaction_rating?: number | null;
  by_category: Record<string, number>;
  by_priority: Record<string, number>;
  by_organization: Record<string, number>;
  agent_workload: Record<string, number>;
}

export interface DrReadinessDTO {
  rpo_target: string;
  rto_target: string;
  retention_policy: { dev_days: number; qa_days: number; prod_days: number };
  recovery_targets_verified: boolean;
  verification_note: string;
  total_backups: number;
  verified_backups_count: number;
  latest_verified_backup?: {
    id: string;
    environment_key: string;
    backup_label: string;
    verified_at?: string | null;
  } | null;
  recent_restores: Array<{
    id: string;
    environment_key: string;
    backup_id: string;
    status: string;
    confirmation_phrase_verified: boolean;
    verification_notes?: string | null;
    started_at: string;
  }>;
}

export interface PlatformOperationalConfigDTO {
  id: string;
  config_key: string;
  environment_key: string;
  category: string;
  value_json: Record<string, unknown>;
  description?: string | null;
  is_runtime_safe: boolean;
  updated_at: string;
}

export interface PlatformMaintenanceAnnouncementDTO {
  id: string;
  environment_key: string;
  title: string;
  message: string;
  status: string;
  affected_services_json: string[];
  scheduled_start_at: string;
  scheduled_end_at: string;
  is_public: boolean;
  created_at: string;
}

export interface PublicStatusPageDTO {
  overall_status: string;
  generated_at: string;
  services: Array<{
    service_key: string;
    display_name: string;
    status: string;
    last_checked_at?: string | null;
    historical_availability_pct?: number | null;
  }>;
  active_incidents: Array<{
    incident_number: string;
    title: string;
    status: string;
    severity: string;
    affected_services: string[];
    summary: string;
    detected_at: string;
  }>;
  resolved_incidents: Array<{
    incident_number: string;
    title: string;
    status: string;
    affected_services: string[];
    summary: string;
    resolved_at?: string | null;
  }>;
  scheduled_maintenance: Array<{
    id: string;
    title: string;
    message: string;
    status: string;
    affected_services: string[];
    scheduled_start_at: string;
    scheduled_end_at: string;
  }>;
}
