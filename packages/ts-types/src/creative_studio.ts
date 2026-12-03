export interface PlatformFormatSpecDTO {
  format_key: string;
  label: string;
  platform: string;
  width: number;
  height: number;
  aspect_ratio: string;
  recommended_safe_margin_pct: number;
}

export interface CapableAiModelDTO {
  provider_key: string;
  provider_name: string;
  model_key: string;
  display_name: string;
  modality: string;
  supported_aspect_ratios: string[];
  supported_resolutions: string[];
  capabilities: string[];
  is_configured: boolean;
  is_sandbox_fallback: boolean;
}

export interface CreativeStudioSettingsDTO {
  id: string;
  organization_id: string;
  max_upload_size_mb: number;
  allowed_mime_types_json: string[];
  allowed_template_categories_json: string[];
  require_approval_for_creatives: boolean;
  require_approval_for_brand_assets: boolean;
  asset_retention_days: number;
  ai_image_generation_enabled: boolean;
  ai_image_editing_enabled: boolean;
  default_export_quality: number;
  virus_scan_mode: string;
  custom_rules_json: Record<string, unknown>;
  updated_at: string;
}

export interface BrandGuidelineDTO {
  id: string;
  organization_id: string;
  business_id: string;
  business_brand_profile_id: string | null;
  brand_voice_profile_id: string | null;
  brand_name: string;
  description: string | null;
  is_default: boolean;
  logo_variants_json: Record<string, string | null>;
  color_palette_json: Record<string, unknown>;
  typography_json: Record<string, unknown>;
  brand_voice: string | null;
  tone_of_communication: string | null;
  visual_style: string | null;
  image_preferences_json: Record<string, unknown>;
  logo_placement_rules_json: Record<string, unknown>;
  spacing_guidance_json: Record<string, unknown>;
  background_preferences_json: Record<string, unknown>;
  approved_messaging_json: string[];
  brand_restrictions_json: string[];
  created_at: string;
  updated_at: string;
}

export interface BrandAssetCollectionDTO {
  id: string;
  organization_id: string;
  business_id: string;
  brand_guideline_id: string | null;
  parent_collection_id: string | null;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface BrandAssetDTO {
  id: string;
  organization_id: string;
  business_id: string;
  brand_guideline_id: string | null;
  collection_id: string | null;
  name: string;
  description: string | null;
  category: string;
  file_type: string;
  mime_type: string;
  width: number | null;
  height: number | null;
  file_size_bytes: number;
  sha256_checksum: string | null;
  signed_preview_url: string | null;
  signed_thumbnail_url: string | null;
  tags_json: string[];
  current_version_number: number;
  approval_status: string;
  active_approval_instance_id: string | null;
  approved_version_number: number | null;
  virus_scan_status: string;
  usage_count: number;
  is_archived: boolean;
  archived_at: string | null;
  uploaded_by_user_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface BrandAssetVersionDTO {
  id: string;
  brand_asset_id: string;
  version_number: number;
  file_type: string;
  mime_type: string;
  width: number | null;
  height: number | null;
  file_size_bytes: number;
  sha256_checksum: string | null;
  change_notes: string | null;
  uploaded_by_user_id: string | null;
  created_at: string;
}

export type CreativeCanvasElementType =
  | "text"
  | "headline"
  | "cta"
  | "image"
  | "logo"
  | "shape"
  | "border"
  | "overlay";

export interface CreativeCanvasElement {
  id: string;
  type: CreativeCanvasElementType;
  name: string;
  x: number;
  y: number;
  width: number;
  height: number;
  opacity: number;
  z_index: number;
  visible: boolean;
  locked: boolean;
  text?: string;
  font_family?: string;
  font_size?: number;
  font_weight?: string;
  text_align?: "left" | "center" | "right";
  color?: string;
  fill_color?: string;
  border_color?: string;
  border_width?: number;
  border_radius?: number;
  placeholder_color?: string;
  asset_url?: string | null;
  brand_asset_id?: string | null;
  ai_media_asset_id?: string | null;
  label?: string;
  crop_x?: number;
  crop_y?: number;
  crop_w?: number;
  crop_h?: number;
}

export interface CreativeCanvasData {
  schema_version: number;
  width: number;
  height: number;
  background: {
    type: string;
    color: string;
    image_url?: string | null;
  };
  grid: {
    enabled: boolean;
    size: number;
    snap: boolean;
  };
  safe_margins: {
    top: number;
    right: number;
    bottom: number;
    left: number;
  };
  elements: CreativeCanvasElement[];
}

export interface DesignTemplateDTO {
  id: string;
  is_system: boolean;
  organization_id: string | null;
  business_id: string | null;
  brand_guideline_id: string | null;
  name: string;
  description: string | null;
  category: string;
  target_platform: string;
  format_preset: string;
  width: number;
  height: number;
  aspect_ratio: string;
  tags_json: string[];
  design_json: CreativeCanvasData;
  is_favorite: boolean;
  current_version_number: number;
  approval_status: string;
  created_at: string;
  updated_at: string;
}

export interface DesignTemplateVersionDTO {
  id: string;
  template_id: string;
  version_number: number;
  design_json: CreativeCanvasData;
  change_notes: string | null;
  created_by_user_id: string | null;
  created_at: string;
}

export interface CreativeProjectDTO {
  id: string;
  organization_id: string;
  business_id: string;
  location_id: string | null;
  brand_guideline_id: string | null;
  campaign_id: string | null;
  name: string;
  description: string | null;
  objective: string | null;
  status: string;
  tags_json: string[];
  created_by_user_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CreativeDocumentDTO {
  id: string;
  organization_id: string;
  project_id: string | null;
  business_id: string;
  location_id: string | null;
  brand_guideline_id: string | null;
  template_id: string | null;
  system_template_id: string | null;
  parent_document_id: string | null;
  ai_content_id: string | null;
  ai_media_asset_id: string | null;
  title: string;
  category: string;
  target_platform: string;
  format_preset: string;
  width: number;
  height: number;
  aspect_ratio: string;
  canvas_json: CreativeCanvasData;
  tags_json: string[];
  needs_manual_review: boolean;
  adaptation_warnings_json: string[];
  status: string;
  approval_status: string;
  active_approval_instance_id: string | null;
  approved_version_number: number | null;
  current_version_number: number;
  created_at: string;
  updated_at: string;
}

export interface CreativeDocumentVersionDTO {
  id: string;
  creative_document_id: string;
  version_number: number;
  width: number;
  height: number;
  canvas_json: CreativeCanvasData;
  change_summary: string | null;
  created_by_user_id: string | null;
  created_at: string;
}

export interface CreativeExportDTO {
  id: string;
  organization_id: string;
  business_id: string;
  creative_document_id: string;
  document_version_number: number;
  export_format: string;
  width: number;
  height: number;
  transparent_background: boolean;
  quality: number;
  file_size_bytes: number;
  sha256_checksum: string | null;
  status: string;
  publishing_media_asset_id: string | null;
  signed_download_url: string | null;
  created_at: string;
}

export interface CreativeUsageDTO {
  id: string;
  brand_asset_id: string | null;
  creative_document_id: string | null;
  creative_export_id: string | null;
  usage_target_type: string;
  usage_target_id: string;
  usage_label: string | null;
  platform: string | null;
  created_at: string;
}

export interface AiCreativeRecommendationsDTO {
  improved_brief: string;
  visual_concepts: string[];
  headlines: string[];
  ctas: string[];
  color_recommendations: Array<{ role?: string; rationale?: string }>;
  improved_image_prompt: string;
  platform_recommendations: string[];
  quality_checks: string[];
  explanation: string;
  provider_key: string;
  model_key: string;
  is_sandbox: boolean;
}

export interface CreativeAnalyticsItemDTO {
  creative_document_id: string;
  parent_document_id: string | null;
  title: string;
  platform: string;
  approval_status: string;
  linked_schedules_count: number;
  impressions: number | null;
  reach: number | null;
  engagement: number | null;
  clicks: number | null;
  conversions: number | null;
  metrics_availability: "MEASURED" | "UNAVAILABLE";
}

export interface CreativeAnalyticsResponseDTO {
  total_creatives: number;
  approved_creatives: number;
  total_brand_assets: number;
  reused_brand_assets: number;
  unused_brand_assets: number;
  avg_approval_turnaround_seconds: number | null;
  limitations_note: string;
  creatives: CreativeAnalyticsItemDTO[];
}

export interface CreativeUsageDashboardDTO {
  projects_count: number;
  templates_count: number;
  brand_assets_count: number;
  storage_used_bytes: number;
  storage_used_mb: number;
  exports_total: number;
  monthly_consumed: Record<string, number>;
  plan_allowances: Record<string, number | null>;
}

export interface AdminSystemTemplateSummaryDTO {
  id: string;
  template_key: string;
  name: string;
  category: string;
  target_platform: string;
  width: number;
  height: number;
  version: number;
  is_active: boolean;
}
