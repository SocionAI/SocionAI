export type StudioSubTab =
  | "creative_studio"
  | "social"
  | "blog"
  | "seo"
  | "image"
  | "video"
  | "library"
  | "prompts"
  | "usage"
  | "settings";

export const SOCIAL_PLATFORMS = [
  "instagram",
  "facebook",
  "linkedin",
  "x",
  "youtube",
  "pinterest",
  "google_business_profile",
  "whatsapp",
] as const;

export const VOICE_PRESETS = [
  "PROFESSIONAL",
  "FRIENDLY",
  "CONVERSATIONAL",
  "PREMIUM",
  "LUXURY",
  "EDUCATIONAL",
  "PROMOTIONAL",
  "INFORMATIVE",
  "HUMOROUS",
  "INSPIRATIONAL",
  "FORMAL",
  "CUSTOM",
] as const;

export const REFINE_ACTIONS = [
  { key: "REWRITE", label: "Rewrite" },
  { key: "IMPROVE_GRAMMAR", label: "Fix Grammar" },
  { key: "SHORTEN", label: "Shorten" },
  { key: "EXPAND", label: "Expand" },
  { key: "SIMPLIFY", label: "Simplify" },
  { key: "MAKE_PROFESSIONAL", label: "Make Professional" },
  { key: "MAKE_CONVERSATIONAL", label: "Make Conversational" },
  { key: "ADD_HASHTAGS", label: "Add Hashtags" },
  { key: "IMPROVE_SEO", label: "Improve SEO" },
  { key: "STRONGER_HEADLINES", label: "Stronger Headlines" },
  { key: "IMPROVE_CTA", label: "Improve CTA" },
  { key: "TRANSLATE", label: "Translate" },
  { key: "ADAPT_PLATFORM", label: "Adapt Platform" },
  { key: "ALTERNATIVE", label: "Alternative Version" },
] as const;

export const IMAGE_FORMATS = [
  "SQUARE_SOCIAL",
  "PORTRAIT_SOCIAL",
  "LANDSCAPE_SOCIAL",
  "STORY_REEL_COVER",
  "YOUTUBE_THUMBNAIL",
  "PROMOTIONAL_BANNER",
] as const;
