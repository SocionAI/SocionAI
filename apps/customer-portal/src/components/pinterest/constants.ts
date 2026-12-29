export type PinterestMediaSourceOption =
  | "image_url"
  | "image_base64"
  | "multiple_image_urls"
  | "video_id";

export type PinterestPublishMode = "PUBLISH_NOW" | "SCHEDULE" | "DRAFT" | "APPROVAL";
export type PinterestBoardPrivacy = "PUBLIC" | "PROTECTED" | "SECRET";
export type PinterestMediaKind = "IMAGE" | "VIDEO";

export const DEFAULT_PINTEREST_LOOKBACK_DAYS = 14;
