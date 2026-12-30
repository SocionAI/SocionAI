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
type AiStudioMode = "copy" | "image_prompt";

interface MobileBusinessOption {
  id: string;
  name?: string;
}

interface MobileAiCopyResponse {
  items?: Array<{
    id?: string;
    body_text?: string;
    title?: string;
  }>;
}

interface MobileImagePromptResponse {
  enhanced_prompt?: string;
}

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

interface MobileDestinationItem {
  provider_key: string;
  external_account_ref_id: string;
  destination_label: string;
  business_id?: string | null;
  is_eligible_to_publish?: boolean;
}

interface MobileCalendarItem {
  id: string;
  schedule_id?: string | null;
  provider?: string;
  title?: string | null;
  text_preview?: string;
  status?: string;
  destination_label?: string | null;
  scheduled_at?: string | null;
}

interface MobileCalendarResponse {
  total?: number;
  items?: MobileCalendarItem[];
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

  const activeOrg =
    session?.organizations?.find((o) => o.organization_id === activeOrgId) ??
    session?.organizations?.[0];
  const isViewer = activeOrg?.role === "VIEWER";

  const [subTab, setSubTab] = useState<StudioSubTab>("compose");
  const [posts, setPosts] = useState<MobileCalendarItem[]>([]);
  const [destinations, setDestinations] = useState<MobileDestinationItem[]>([]);
  const [businesses, setBusinesses] = useState<MobileBusinessOption[]>([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState<string>("");
  const [channel, setChannel] = useState<string>("linkedin");
  const [postTitle, setPostTitle] = useState("");
  const [content, setContent] = useState("");
  const [mode, setMode] = useState<"DRAFT" | "SCHEDULED">("DRAFT");
  const [schedulePreset, setSchedulePreset] = useState<"1h" | "tomorrow9" | "custom">("1h");
  const [customIso, setCustomIso] = useState("");
  const [attachedMediaAssetId, setAttachedMediaAssetId] = useState<string | null>(null);
  const [attachedMediaName, setAttachedMediaName] = useState<string | null>(null);
  const [actingScheduleId, setActingScheduleId] = useState<string | null>(null);

  // AI Creative Studio state
  const [aiMode, setAiMode] = useState<AiStudioMode>("copy");
  const [aiProvider, setAiProvider] = useState<"gemini" | "openai" | "anthropic">("gemini");
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiDraft, setAiDraft] = useState("");
  const [aiDraftContentId, setAiDraftContentId] = useState<string | null>(null);
  const [submittingApproval, setSubmittingApproval] = useState(false);

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadPosts = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileCalendarResponse>(
        apiBaseUrl,
        "/api/v1/publishing/calendar?view_mode=month&timezone=UTC",
        {
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      setPosts(Array.isArray(data?.items) ? data.items : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load publishing queue.");
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  const loadDestinations = useCallback(async () => {
    if (!session?.access_token) return;
    try {
      const list = await mobileApiRequest<MobileDestinationItem[]>(
        apiBaseUrl,
        "/api/v1/publishing/destinations",
        {
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      setDestinations(Array.isArray(list) ? list : []);
    } catch {
      // Non-fatal on mount; Save/Schedule validates eligible destination explicitly.
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  const loadBusinesses = useCallback(async () => {
    if (!session?.access_token) return;
    try {
      const list = await mobileApiRequest<MobileBusinessOption[]>(
        apiBaseUrl,
        "/api/v1/businesses",
        {
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      const safeList = Array.isArray(list) ? list : [];
      setBusinesses(safeList);
      if (safeList.length > 0 && !safeList.some((b) => b.id === selectedBusinessId)) {
        setSelectedBusinessId(safeList[0]!.id);
      }
    } catch {
      // Non-fatal on mount; AI generation validates business selection explicitly.
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId, selectedBusinessId]);

  useEffect(() => {
    void loadPosts();
    void loadDestinations();
    void loadBusinesses();
  }, [loadPosts, loadDestinations, loadBusinesses]);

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
    if (isViewer || !session?.access_token) return;
    if (!selectedBusinessId) {
      setErr("Create or select a business profile first before attaching media.");
      return;
    }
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
      const mediaKind = picked.mimeType.startsWith("video/")
        ? "VIDEO"
        : picked.mimeType === "application/pdf"
          ? "DOCUMENT"
          : "IMAGE";
      const presign = await mobileApiRequest<{
        media_asset_id: string;
        presigned_upload_url: string;
      }>(apiBaseUrl, "/api/v1/publishing/media/presign", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: {
          business_id: selectedBusinessId,
          media_kind: mediaKind,
          filename: picked.fileName,
          mime_type: picked.mimeType || "image/jpeg",
          byte_length: Math.max(1, picked.sizeBytes),
        },
      });
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/publishing/media/${presign.media_asset_id}/complete`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      setAttachedMediaName(picked.fileName);
      setAttachedMediaAssetId(presign.media_asset_id);
      setInfo(`Media "${picked.fileName}" staged and completed via S3 presign.`);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Unable to prepare media upload.");
    }
  };

  const handleSavePost = async () => {
    if (isViewer) return;
    if (!selectedBusinessId) {
      setErr("Create or select a business profile first.");
      return;
    }
    if (!content.trim()) {
      setErr("Enter post copy before saving.");
      return;
    }
    const matchingDest =
      destinations.find(
        (d) =>
          d.provider_key === channel &&
          d.is_eligible_to_publish !== false &&
          (!d.business_id || d.business_id === selectedBusinessId),
      ) ?? destinations.find((d) => d.provider_key === channel);
    if (!matchingDest) {
      setErr(`Connect an eligible ${channel.toUpperCase()} account in Growth → Channels first.`);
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
      const derivedTitle =
        postTitle.trim() || content.trim().slice(0, 60) || `${channel.toUpperCase()} Post`;
      const result = await requestWithOfflineSupport("/api/v1/publishing/schedules", {
        method: "POST",
        label: `Schedule ${channel} post`,
        body: {
          business_id: selectedBusinessId,
          title: derivedTitle,
          base_body: content.trim(),
          media_asset_ids: attachedMediaAssetId ? [attachedMediaAssetId] : [],
          content_type: "SOCIAL_POST",
          timezone: "UTC",
          save_as_draft: mode === "DRAFT",
          ...(scheduledAt ? { scheduled_at: scheduledAt } : {}),
          targets: [
            {
              provider_key: matchingDest.provider_key,
              external_account_ref_id: matchingDest.external_account_ref_id,
              destination_label: matchingDest.destination_label,
            },
          ],
        },
      });
      setPostTitle("");
      setContent("");
      setAttachedMediaName(null);
      setAttachedMediaAssetId(null);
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

  const handleScheduleAction = async (
    scheduleId: string,
    action: "pause" | "resume" | "cancel",
  ) => {
    if (isViewer || !session?.access_token) return;
    setActingScheduleId(scheduleId);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/publishing/schedules/${scheduleId}/${action}`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      setInfo(`Schedule ${action}d.`);
      await loadPosts();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : `Unable to ${action} schedule.`);
    } finally {
      setActingScheduleId(null);
    }
  };

  const handleGenerateAi = async () => {
    if (isViewer) return;
    if (!aiPrompt.trim() || aiPrompt.trim().length < 3 || !session?.access_token) {
      setErr("Enter a creative brief or topic (at least 3 characters).");
      return;
    }
    if (!selectedBusinessId) {
      setErr("Create or select a business profile first to ground AI generation.");
      return;
    }
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      if (aiMode === "image_prompt") {
        const res = await mobileApiRequest<MobileImagePromptResponse>(
          apiBaseUrl,
          "/api/v1/ai/generate/image-prompt",
          {
            method: "POST",
            accessToken: session.access_token,
            organizationId: activeOrgId,
            body: {
              business_id: selectedBusinessId,
              idea: aiPrompt.trim(),
              style_preset: "editorial_photography",
              format_preset: "SQUARE_SOCIAL",
            },
          },
        );
        setAiDraftContentId(null);
        setAiDraft(res.enhanced_prompt ?? "Enhanced image prompt ready.");
        setInfo("Enhanced visual prompt generated from your business brand palette.");
      } else {
        const res = await mobileApiRequest<MobileAiCopyResponse>(
          apiBaseUrl,
          "/api/v1/ai/generate/copy",
          {
            method: "POST",
            accessToken: session.access_token,
            organizationId: activeOrgId,
            includeIdempotencyKey: true,
            body: {
              business_id: selectedBusinessId,
              topic: aiPrompt.trim(),
              provider_key: aiProvider,
              content_type: "SOCIAL_POST",
              category: "SOCIAL_POST",
              platform: channel,
              save_to_library: true,
            },
          },
        );
        const first = res.items?.[0];
        setAiDraftContentId(first?.id ?? null);
        setAiDraft(first?.body_text ?? "Generated draft ready.");
        setInfo(`Generated using ${aiProvider.toUpperCase()}.`);
      }
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "AI generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitDraftForApproval = async () => {
    if (isViewer || !aiDraftContentId || !session?.access_token) return;
    setSubmittingApproval(true);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/approvals/instances/submit", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: {
          target_type: "AI_CONTENT",
          ai_content_id: aiDraftContentId,
        },
      });
      setInfo("Submitted AI draft to Approval Workflow.");
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to submit draft for approval.");
    } finally {
      setSubmittingApproval(false);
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
      {isViewer ? (
        <SocionStatusBanner
          theme={theme}
          message="Read-only Viewer role: creating posts, attaching media, and generating AI drafts are disabled."
          tone="info"
        />
      ) : null}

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
            label="Post Title (Optional)"
            value={postTitle}
            onChangeText={setPostTitle}
            placeholder="Q1 product launch update"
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
                disabled={isViewer}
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
                  placeholder="YYYY-MM-DDTHH:mm:ssZ (UTC)"
                />
              ) : null}
            </>
          ) : null}
          <SocionButton
            theme={theme}
            loading={busy}
            disabled={isViewer || busy}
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
            posts.slice(0, 15).map((p) => {
              const statusUpper = (p.status || "DRAFT").toUpperCase();
              const isActionable =
                !isViewer &&
                Boolean(p.schedule_id) &&
                statusUpper !== "PUBLISHED" &&
                statusUpper !== "CANCELLED";
              const isBusyRow = Boolean(p.schedule_id && actingScheduleId === p.schedule_id);
              return (
                <View
                  key={p.id}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <View style={styles.rowBetween}>
                    <SocionBadge theme={theme} label={(p.provider || "CHANNEL").toUpperCase()} tone="primary" />
                    <SocionBadge
                      theme={theme}
                      label={statusUpper}
                      tone={statusUpper === "PUBLISHED" ? "success" : "neutral"}
                    />
                  </View>
                  <Text style={[styles.postText, { color: theme.textPrimary }]}>
                    {p.title || p.text_preview || "Scheduled Post"}
                  </Text>
                  {p.destination_label ? (
                    <Text style={[styles.metaText, { color: theme.textMuted }]}>
                      Destination: {p.destination_label}
                    </Text>
                  ) : null}
                  {p.scheduled_at ? (
                    <Text style={[styles.metaText, { color: theme.textMuted }]}>
                      Scheduled: {p.scheduled_at}
                    </Text>
                  ) : null}
                  {isActionable && p.schedule_id ? (
                    <View style={[styles.rowGap, { marginTop: 4 }]}>
                      {statusUpper === "PAUSED" ? (
                        <View style={{ flex: 1 }}>
                          <SocionButton
                            theme={theme}
                            variant="outline"
                            disabled={isBusyRow}
                            loading={isBusyRow}
                            label="Resume"
                            onPress={() => void handleScheduleAction(p.schedule_id!, "resume")}
                          />
                        </View>
                      ) : (
                        <View style={{ flex: 1 }}>
                          <SocionButton
                            theme={theme}
                            variant="outline"
                            disabled={isBusyRow}
                            loading={isBusyRow}
                            label="Pause"
                            onPress={() => void handleScheduleAction(p.schedule_id!, "pause")}
                          />
                        </View>
                      )}
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          variant="outline"
                          disabled={isBusyRow}
                          label="Cancel"
                          onPress={() => void handleScheduleAction(p.schedule_id!, "cancel")}
                        />
                      </View>
                    </View>
                  ) : null}
                </View>
              );
            })
          )}
        </SocionCard>
      ) : null}

      {subTab === "ai_studio" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="AI Creative Studio"
            subtitle="Brand-grounded copy & visual prompt generation with two-phase FinOps metering"
          />
          <SocionChipGroup
            theme={theme}
            value={aiMode}
            onChange={(next) => {
              setAiMode(next);
              setAiDraft("");
              setAiDraftContentId(null);
            }}
            options={[
              { value: "copy", label: "Copy Draft" },
              { value: "image_prompt", label: "Image Prompt" },
            ]}
          />
          {businesses.length > 1 ? (
            <SocionChipGroup
              theme={theme}
              value={selectedBusinessId}
              onChange={setSelectedBusinessId}
              options={businesses.map((b) => ({
                value: b.id,
                label: b.name || "Business",
              }))}
            />
          ) : null}
          {aiMode === "copy" ? (
            <SocionChipGroup
              theme={theme}
              value={aiProvider}
              onChange={setAiProvider}
              options={[...AI_PROVIDERS]}
            />
          ) : null}
          <SocionInput
            theme={theme}
            label={aiMode === "image_prompt" ? "Visual Concept Idea" : "Creative Prompt"}
            value={aiPrompt}
            onChangeText={setAiPrompt}
            placeholder={
              aiMode === "image_prompt"
                ? "Minimalist studio shot of organic coffee pour-over in morning light..."
                : "Announce our Q1 enterprise social analytics launch..."
            }
            multiline
          />
          <SocionButton
            theme={theme}
            loading={busy}
            disabled={isViewer || busy}
            label={aiMode === "image_prompt" ? "Enhance Image Prompt" : "Generate Brand Draft"}
            onPress={() => void handleGenerateAi()}
          />
          {aiDraft ? (
            <View style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}>
              <Text style={[styles.postText, { color: theme.textPrimary }]}>{aiDraft}</Text>
              {aiDraftContentId && !isViewer ? (
                <View style={{ marginTop: 8 }}>
                  <SocionButton
                    theme={theme}
                    variant="outline"
                    loading={submittingApproval}
                    disabled={submittingApproval}
                    label="Submit for Approval"
                    onPress={() => void handleSubmitDraftForApproval()}
                  />
                </View>
              ) : null}
              {!isViewer ? (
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
              ) : null}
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
