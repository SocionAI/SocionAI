export type YouTubePrivacyStatus = "private" | "unlisted" | "public";
export type YouTubePublishMode = "PUBLISH_NOW" | "SCHEDULE" | "DRAFT" | "APPROVAL";

export interface YouTubeComparisonResult {
  video_db_id: string;
  title: string;
  total_views: number;
  total_minutes_watched: number;
  total_likes: number;
  total_comments: number;
}

export function formatShortLabel(ratio: string, durationSec: number): boolean {
  const norm = ratio.trim().toLowerCase();
  return (norm === "9:16" || norm === "1:1") && durationSec > 0 && durationSec <= 180;
}
