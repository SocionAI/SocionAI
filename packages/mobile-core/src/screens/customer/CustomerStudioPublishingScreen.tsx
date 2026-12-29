import React, { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../../apiClient";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionChipGroup,
  SocionEmptyState,
  SocionInput,
  SocionSectionHeader,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { useCustomerMobile } from "../../customerSession";

type StudioSubTab = "compose" | "calendar" | "ai_studio";

const CHANNELS = [
  { value: "linkedin", label: "LinkedIn" },
  { value: "facebook", label: "Facebook" },
  { value: "instagram", label: "Instagram" },
  { value: "x", label: "X" },
  { value: "google_business", label: "GBP" },
  { value: "youtube", label: "YouTube" },
  { value: "pinterest", label: "Pinterest" },
  { value: "tiktok", label: "TikTok" },
] as const;

const AI_PROVIDERS = [
  { value: "gemini", label: "Gemini" },
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Claude" },
] as const;

interface PostItem {
  id: string;
  content?: string;
  platform?: string;
  status?: string;
  scheduled_at?: string | null;
  media_urls?: string[];
}

export interface MobilePickedMedia {
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  uri?: string;
}

export function CustomerStudioPublishingScreen({
  onPickMedia,
}: {
  onPickMedia?: () => Promise<MobilePickedMedia | null>;
}): React.ReactElement {
  const { apiBaseUrl, session, activeOrgId, theme, requestWithOfflineSupport } =
    useCustomerMobile();

  const [subTab, setSubTab] = useState<StudioSubTab>("compose");
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [channel, setChannel] = useState<string>("linkedin");
  const [content, setContent] = useState("");
  const [mode, setMode] = useState<"DRAFT" | "SCHEDULED">("DRAFT");
  const [schedulePreset, setSchedulePreset] = useState<"1h" | "tomorrow9" | "custom">("1h");
  const [customIso, setCustomIso] = useState("");
  const [attachedMediaUrl, setAttachedMediaUrl] = useState<string | null>(null);
  const [attachedMediaName, setAttachedMediaName] = useState<string | null>(null);

  // AI Creative Studio state
  const [aiProvider, setAiProvider] = useState<"gemini" | "openai" | "anthropic">("gemini");
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiDraft, setAiDraft] = useState("");

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadPosts = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    try {
      const data = await mobileApiRequest<PostItem[]>(apiBaseUrl, "/api/v1/publishing/posts", {
        accessToken: session.access_token,
        organizationId: activeOrgId,
      });
      setPosts(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load publishing queue.");
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void loadPosts();
  }, [loadPosts]);

  const computeScheduledIso = (): string | undefined => {
    if (mode !== "SCHEDULED") return undefined;
    if (schedulePreset === "1h") {
      return new Date(Date.now() + 3600_000).toISOString();
    }
    if (schedulePreset === "tomorrow9") {
      const d = new Date(Date.now() + 86400_000);
      d.setUTCHours(9, 0, 0, 0);
      return d.toISOString();
    }
    return customIso.trim() || undefined;
  };

  const handleAttachMedia = async () => {
    if (!session?.access_token) return;
    setErr(null);
    setInfo(null);
    try {
      const picked = onPickMedia
        ? await onPickMedia()
        : {
            fileName: `socion-mobile-${Date.now()}.jpg`,
            mimeType: "image/jpeg",
            sizeBytes: 128000,
          };
      if (!picked) return;
      const presign = await mobileApiRequest<{
        presigned_upload_url: string;
        public_url?: string;
        s3_key?: string;
      }>(apiBaseUrl, "/api/v1/publishing/media/presign", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: {
          filename: picked.fileName,
          content_type: picked.mimeType,
          size_bytes: picked.sizeBytes,
        },
      });
      setAttachedMediaName(picked.fileName);
      setAttachedMediaUrl(presign.public_url ?? presign.s3_key ?? presign.presigned_upload_url);
      setInfo(`Media "${picked.fileName}" prepared via S3 presign.`);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Unable to prepare media upload.");
    }
  };

  const handleSavePost = async () => {
    if (!content.trim()) {
      setErr("Enter post copy before saving.");
      return;
    }
    const scheduledAt = computeScheduledIso();
    if (mode === "SCHEDULED" && !scheduledAt) {
      setErr("Select a schedule preset or enter an ISO timestamp.");
      return;
    }
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      const result = await requestWithOfflineSupport("/api/v1/publishing/posts", {
        method: "POST",
        label: `Publish ${channel} post`,
        body: {
          content: content.trim(),
          platform: channel,
          status: mode,
          ...(scheduledAt ? { scheduled_at: scheduledAt } : {}),
          ...(attachedMediaUrl ? { media_urls: [attachedMediaUrl] } : {}),
        },
      });
      setContent("");
      setAttachedMediaName(null);
      setAttachedMediaUrl(null);
      if (result.queued) {
        setInfo("Post queued offline and will sync automatically.");
      } else {
        setInfo(mode === "SCHEDULED" ? "Post scheduled." : "Draft saved.");
        await loadPosts();
      }
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to save post.");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateAi = async () => {
    if (!aiPrompt.trim() || !session?.access_token) {
      setErr("Enter a creative brief or topic.");
      return;
    }
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      const res = await mobileApiRequest<{ content?: string; generated_text?: string }>(
        apiBaseUrl,
        "/api/v1/ai/generate/copy",
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
          body: {
            prompt: aiPrompt.trim(),
            provider: aiProvider,
            content_type: "social_post",
            platform: channel,
          },
        },
      );
      setAiDraft(res.content ?? res.generated_text ?? "Generated draft ready.");
      setInfo(`Generated using ${aiProvider.toUpperCase()}.`);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "AI generation failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <SocionChipGroup
        theme={theme}
        value={subTab}
        onChange={setSubTab}
        options={[
          { value: "compose", label: "Compose & Schedule" },
          { value: "calendar", label: `Queue (${posts.length})` },
          { value: "ai_studio", label: "AI Creative Studio" },
        ]}
      />

      <SocionStatusBanner theme={theme} message={err} tone="error" />
      <SocionStatusBanner theme={theme} message={info} tone="success" />

      {subTab === "compose" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Omnichannel Composer"
            subtitle="Draft, attach media, and schedule across connected channels"
          />
          <SocionChipGroup
            theme={theme}
            value={channel}
            onChange={setChannel}
            options={[...CHANNELS]}
          />
          <SocionInput
            theme={theme}
            label="Post Content"
            value={content}
            onChangeText={setContent}
            placeholder="Write your campaign update, announcement, or offer..."
            multiline
          />
          <View style={styles.rowGap}>
            <View style={{ flex: 1 }}>
              <SocionButton
                theme={theme}
                variant="outline"
                label={attachedMediaName ? `Attached: ${attachedMediaName}` : "Attach Image / Media"}
                onPress={() => void handleAttachMedia()}
              />
            </View>
          </View>
          <SocionChipGroup
            theme={theme}
            value={mode}
            onChange={setMode}
            options={[
              { value: "DRAFT", label: "Save as Draft" },
              { value: "SCHEDULED", label: "Schedule Post" },
            ]}
          />
          {mode === "SCHEDULED" ? (
            <>
              <SocionChipGroup
                theme={theme}
                value={schedulePreset}
                onChange={setSchedulePreset}
                options={[
                  { value: "1h", label: "In 1 Hour" },
                  { value: "tomorrow9", label: "Tomorrow 09:00 UTC" },
                  { value: "custom", label: "Custom ISO" },
                ]}
              />
              {schedulePreset === "custom" ? (
                <SocionInput
                  theme={theme}
                  label="Custom Schedule Timestamp (UTC ISO)"
                  value={customIso}
                  onChangeText={setCustomIso}
                  placeholder="2026-12-28T10:00:00Z"
                />
              ) : null}
            </>
          ) : null}
          <SocionButton
            theme={theme}
            loading={busy}
            label={mode === "SCHEDULED" ? "Schedule Post" : "Save Post Draft"}
            onPress={() => void handleSavePost()}
          />
        </SocionCard>
      ) : null}

      {subTab === "calendar" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title={`Content Calendar & Queue (${posts.length})`}
            subtitle="Synchronized with Web Content Calendar"
            actionLabel="Refresh"
            onAction={() => void loadPosts()}
          />
          {posts.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No scheduled or draft posts"
              description="Create a post in Compose & Schedule or generate one in AI Creative Studio."
              actionLabel="Compose Post"
              onAction={() => setSubTab("compose")}
            />
          ) : (
            posts.slice(0, 15).map((p) => (
              <View
                key={p.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <View style={styles.rowBetween}>
                  <SocionBadge theme={theme} label={(p.platform || "CHANNEL").toUpperCase()} tone="primary" />
                  <SocionBadge
                    theme={theme}
                    label={p.status || "DRAFT"}
                    tone={p.status === "PUBLISHED" ? "success" : "neutral"}
                  />
                </View>
                <Text style={[styles.postText, { color: theme.textPrimary }]}>
                  {p.content || "Scheduled Post"}
                </Text>
                {p.scheduled_at ? (
                  <Text style={[styles.metaText, { color: theme.textMuted }]}>
                    Scheduled: {p.scheduled_at}
                  </Text>
                ) : null}
              </View>
            ))
          )}
        </SocionCard>
      ) : null}

      {subTab === "ai_studio" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="AI Creative Studio"
            subtitle="Brand-grounded copy generation with two-phase FinOps metering"
          />
          <SocionChipGroup
            theme={theme}
            value={aiProvider}
            onChange={setAiProvider}
            options={[...AI_PROVIDERS]}
          />
          <SocionInput
            theme={theme}
            label="Creative Prompt"
            value={aiPrompt}
            onChangeText={setAiPrompt}
            placeholder="Announce our Q1 enterprise social analytics launch..."
            multiline
          />
          <SocionButton
            theme={theme}
            loading={busy}
            label="Generate Brand Draft"
            onPress={() => void handleGenerateAi()}
          />
          {aiDraft ? (
            <View style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}>
              <Text style={[styles.postText, { color: theme.textPrimary }]}>{aiDraft}</Text>
              <TouchableOpacity
                style={{ marginTop: 8 }}
                onPress={() => {
                  setContent(aiDraft);
                  setSubTab("compose");
                }}
              >
                <Text style={{ color: theme.primary, fontWeight: "700", fontSize: 12 }}>
                  Use in Post Composer →
                </Text>
              </TouchableOpacity>
            </View>
          ) : null}
        </SocionCard>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14 },
  rowGap: { flexDirection: "row", gap: 10 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listItem: { borderWidth: 1, borderRadius: 10, padding: 12, gap: 6 },
  postText: { fontSize: 13, lineHeight: 19 },
  metaText: { fontSize: 11 },
});
