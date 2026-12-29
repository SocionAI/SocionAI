// Content Approvals (Prompt 29) & Unified Social Inbox (Prompt 30) DTOs

export interface ApprovalWorkflowStageDTO {
  id: string;
  stage_order: number;
  stage_key: string;
  name: string;
  description?: string | null;
  stage_type: string;
  is_mandatory: boolean;
  approval_rule: string;
  required_approvals_count: number;
  mandatory_final_approver_user_id?: string | null;
  condition_json: Record<string, unknown>;
  reviewer_targets_json: Array<Record<string, unknown>>;
  sla_hours?: number | null;
  reminder_hours_before_due?: number | null;
  allow_delegation: boolean;
  allow_reassignment: boolean;
  allow_bulk: boolean;
}

export interface ApprovalWorkflowResponseDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  name: string;
  slug: string;
  description?: string | null;
  template_key?: string | null;
  applicable_content_types_json: string[];
  applicable_platforms_json: string[];
  is_active: boolean;
  is_default: boolean;
  priority: number;
  effective_from?: string | null;
  effective_to?: string | null;
  current_version_number: number;
  active_version_id?: string | null;
  allow_self_approval: boolean;
  allow_bulk_approval: boolean;
  auto_invalidate_on_edit: boolean;
  rejection_behavior: string;
  revision_behavior: string;
  created_by_user_id?: string | null;
  created_at: string;
  updated_at: string;
  stages: ApprovalWorkflowStageDTO[];
}

export interface WorkflowTemplateDTO {
  template_key: string;
  name: string;
  description: string;
  category: string;
  applicable_content_types: string[];
  applicable_platforms: string[];
  allow_self_approval: boolean;
  allow_bulk_approval: boolean;
  rejection_behavior: string;
  revision_behavior: string;
  stages: Array<Record<string, unknown>>;
}

export interface ApprovalTaskResponseDTO {
  id: string;
  organization_id: string;
  business_id: string;
  business_name?: string | null;
  location_id?: string | null;
  location_name?: string | null;
  instance_id: string;
  stage_id?: string | null;
  stage_order: number;
  stage_key: string;
  stage_name: string;
  assignment_type: string;
  assigned_user_id?: string | null;
  assigned_user_name?: string | null;
  assigned_role?: string | null;
  assigned_team_id?: string | null;
  assigned_team_name?: string | null;
  original_assigned_user_id?: string | null;
  delegated_to_user_id?: string | null;
  delegation_id?: string | null;
  is_optional_reviewer: boolean;
  is_mandatory_final: boolean;
  status: string;
  due_at?: string | null;
  is_overdue?: boolean;
  acted_by_user_id?: string | null;
  acted_at?: string | null;
  decision_comment?: string | null;
  content_version_number: number;
  content_title: string;
  content_type: string;
  target_platforms: string[];
  creator_user_id?: string | null;
  creator_name?: string | null;
  submitted_at?: string | null;
  approval_status: string;
  priority: string;
  latest_comment?: string | null;
  created_at: string;
}

export interface ApprovalInstanceSummaryDTO {
  id: string;
  organization_id: string;
  business_id: string;
  business_name?: string | null;
  location_id?: string | null;
  location_name?: string | null;
  workflow_id: string;
  workflow_name?: string | null;
  workflow_version_id: string;
  workflow_version_number: number;
  target_type: string;
  content_schedule_id?: string | null;
  ai_content_id?: string | null;
  channel_provider_key?: string | null;
  channel_entity_id?: string | null;
  submitted_version_number: number;
  approved_version_number?: number | null;
  current_content_version_number?: number;
  version_is_current?: boolean;
  content_snapshot_hash: string;
  content_snapshot_json?: Record<string, unknown>;
  status: string;
  current_stage_order: number;
  total_stages: number;
  priority: string;
  submitted_by_user_id?: string | null;
  submitted_by_name?: string | null;
  submitted_at: string;
  due_at?: string | null;
  is_overdue?: boolean;
  completed_at?: string | null;
  last_activity_at: string;
  invalidated_reason?: string | null;
  submission_notes?: string | null;
  created_at: string;
}

export interface ApprovalCommentResponseDTO {
  id: string;
  organization_id: string;
  business_id: string;
  location_id?: string | null;
  instance_id?: string | null;
  content_schedule_id?: string | null;
  ai_content_id?: string | null;
  parent_comment_id?: string | null;
  author_user_id?: string | null;
  author_name?: string | null;
  author_email?: string | null;
  comment_type: string;
  body: string;
  mentions_json?: Array<Record<string, unknown>>;
  content_version_number?: number | null;
  is_resolved: boolean;
  resolved_by_user_id?: string | null;
  resolved_at?: string | null;
  edit_history_json?: Array<Record<string, unknown>>;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface ContentVersionDiffResponseDTO {
  from_version: number;
  to_version: number;
  has_changes: boolean;
  fields: Array<{
    field: string;
    from_value: unknown;
    to_value: unknown;
    changed: boolean;
    unified_diff: string[];
  }>;
}

export interface ApprovalContentVersionDTO {
  version_number: number;
  edit_action: string;
  body_text: string;
  snapshot_hash: string;
  created_at: string;
}

export interface ApprovalTimelineEventDTO {
  event_id: string;
  title: string;
  description: string;
  actor_name?: string | null;
  timestamp: string;
}

export interface ApprovalInstanceDetailDTO extends ApprovalInstanceSummaryDTO {
  tasks: ApprovalTaskResponseDTO[];
  decisions: Array<Record<string, unknown>>;
  comments: ApprovalCommentResponseDTO[];
  versions: ApprovalContentVersionDTO[];
  timeline: ApprovalTimelineEventDTO[];
  publish_gate_allowed?: boolean;
  publish_gate_reason?: string | null;
}

export interface ApprovalDelegationResponseDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  workflow_id?: string | null;
  delegator_user_id: string;
  delegator_name?: string | null;
  delegator_email?: string | null;
  delegate_user_id: string;
  delegate_name?: string | null;
  delegate_email?: string | null;
  authorized_by_user_id?: string | null;
  starts_at: string;
  ends_at: string;
  status: string;
  allow_subdelegation: boolean;
  reason?: string | null;
  created_at: string;
}

export interface ApprovalMentionCandidateDTO {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  business_role?: string | null;
}

export interface ApprovalMetricsResponseDTO {
  total_instances: number;
  pending_count: number;
  in_review_count: number;
  revision_requested_count: number;
  approved_count: number;
  rejected_count: number;
  withdrawn_count: number;
  overdue_tasks_count: number;
  average_turnaround_hours: number;
  approval_rate_percent: number;
  rejection_rate_percent: number;
  revision_rate_percent: number;
  bottleneck_stages?: Array<Record<string, unknown>>;
}

export interface ApprovalAuditLogDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  actor_user_id?: string | null;
  instance_id?: string | null;
  workflow_id?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  severity: string;
  details_json: Record<string, unknown>;
  created_at: string;
}

export interface ApprovalBulkActionResponseDTO {
  total_requested: number;
  succeeded_count: number;
  failed_count: number;
  results: Array<{
    task_id: string;
    instance_id?: string | null;
    success: boolean;
    status?: string | null;
    error_code?: string | null;
    error_message?: string | null;
  }>;
}

// ── Unified Social Inbox (Prompt 30) ──
export interface InboxCapabilityMatrixItemDTO {
  platform: string;
  display_name: string;
  supported_interaction_types: string[];
  supports_direct_messages: boolean;
  supports_comments: boolean;
  supports_comment_reply: boolean;
  supports_comment_hide: boolean;
  supports_comment_delete: boolean;
  supports_reviews: boolean;
  supports_review_reply: boolean;
  supports_review_delete: boolean;
  supports_attachments: boolean;
  supports_manual_engagement: boolean;
  messaging_window_hours?: number | null;
  app_review_required: boolean;
  unsupported_reasons: string[];
  tier_notes?: string | null;
  connected_accounts_count?: number;
  missing_scopes?: string[];
}

export interface InboxContactSummaryDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  platform: string;
  external_user_id: string;
  whatsapp_contact_id?: string | null;
  linked_primary_contact_id?: string | null;
  verified_link_method?: string | null;
  display_name: string;
  handle?: string | null;
  phone_e164?: string | null;
  email?: string | null;
  profile_url?: string | null;
  avatar_url?: string | null;
  lead_status: string;
  lead_score: number;
  is_vip: boolean;
  interaction_count: number;
  last_interaction_at?: string | null;
}

export interface InboxLabelDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  name: string;
  slug: string;
  color_hex: string;
  description?: string | null;
  created_at: string;
}

export interface InboxItemDTO {
  id: string;
  organization_id: string;
  conversation_id: string;
  platform: string;
  external_interaction_id: string;
  parent_external_id?: string | null;
  contact_id?: string | null;
  sender_user_id?: string | null;
  sender_name?: string | null;
  direction: string;
  item_type: string;
  body_text: string;
  attachments_json?: Array<Record<string, unknown>>;
  occurred_at: string;
  delivery_status: string;
  failure_code?: string | null;
  failure_reason?: string | null;
  approval_instance_id?: string | null;
  is_hidden: boolean;
  is_liked?: boolean | null;
  is_reposted?: boolean | null;
  sync_status: string;
}

export interface InboxAiDraftDTO {
  id: string;
  conversation_id: string;
  assist_action: string;
  tone?: string | null;
  target_language?: string | null;
  draft_text: string;
  detected_sentiment?: string | null;
  detected_intent?: string | null;
  is_potential_lead?: boolean | null;
  confidence_score?: number | null;
  prompt_tokens: number;
  completion_tokens: number;
  status: string;
  created_at: string;
}

export interface InboxConversationSummaryDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  connection_id?: string | null;
  platform: string;
  interaction_type: string;
  external_conversation_id: string;
  external_account_id?: string | null;
  external_post_id?: string | null;
  external_post_url?: string | null;
  status: string;
  priority: string;
  sentiment: string;
  intent: string;
  is_potential_lead: boolean;
  lead_status: string;
  assigned_user_id?: string | null;
  assigned_team_id?: string | null;
  unread_count: number;
  item_count: number;
  first_inbound_at?: string | null;
  last_inbound_at?: string | null;
  last_outbound_at?: string | null;
  first_response_at?: string | null;
  resolved_at?: string | null;
  last_activity_at: string;
  sla_first_response_due_at?: string | null;
  sla_resolution_due_at?: string | null;
  sla_status: string;
  messaging_window_expires_at?: string | null;
  star_rating?: number | null;
  has_owner_reply: boolean;
  is_pinned?: boolean;
  pinned_at?: string | null;
  auto_translate_enabled?: boolean;
  customer_language?: string | null;
  agent_language?: string;
  sync_status: string;
  requires_reply_approval: boolean;
  last_message_preview?: string | null;
  subject_title?: string | null;
  primary_contact?: InboxContactSummaryDTO | null;
  labels: InboxLabelDTO[];
}

export interface InboxConversationDetailDTO extends InboxConversationSummaryDTO {
  items: InboxItemDTO[];
  internal_notes: Array<{
    id: string;
    organization_id: string;
    conversation_id: string;
    author_user_id?: string | null;
    author_name?: string | null;
    body: string;
    mentioned_user_ids_json?: string[];
    is_internal?: boolean;
    edited_at?: string | null;
    created_at: string;
  }>;
  assignment_history: Array<Record<string, unknown>>;
  ai_drafts: InboxAiDraftDTO[];
  provider_metadata_json?: Record<string, unknown>;
}

export interface InboxConversationListResponseDTO {
  items: InboxConversationSummaryDTO[];
  total: number;
  unread_total: number;
}

export interface InboxSavedViewDTO {
  id: string;
  name: string;
  description?: string | null;
  is_shared: boolean;
  filters_json?: Record<string, unknown>;
  sort_order: number;
}

export interface InboxSavedReplyDTO {
  id: string;
  business_id?: string | null;
  title: string;
  shortcut?: string | null;
  category: string;
  body_template: string;
  platforms_json?: string[];
  is_shared: boolean;
  usage_count: number;
}

export interface InboxSlaPolicyDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  location_id?: string | null;
  name: string;
  description?: string | null;
  platform?: string | null;
  priority?: string | null;
  first_response_target_minutes: number;
  resolution_target_minutes: number;
  warning_threshold_percent: number;
  respect_business_hours: boolean;
  escalation_user_id?: string | null;
  escalation_team_id?: string | null;
  is_default: boolean;
  is_active: boolean;
  created_at: string;
}

export interface InboxSyncSummaryDTO {
  synced_conversations: number;
  synced_by_platform?: Record<string, number>;
  unsupported_skipped?: string[];
}

export interface InboxReputationAnalyticsDTO {
  total_reviews: number;
  average_rating: number;
  replied_count: number;
  pending_reply_count: number;
  response_rate_percent: number;
  rating_distribution: Record<string, number>;
  by_location: Array<{
    location_ref: string;
    replied_count: number;
    total_reviews: number;
    average_rating: number;
  }>;
}

export interface InboxAuditLogDTO {
  id: string;
  organization_id: string;
  business_id?: string | null;
  conversation_id?: string | null;
  item_id?: string | null;
  actor_user_id?: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  severity: string;
  details_json: Record<string, unknown>;
  created_at: string;
}
