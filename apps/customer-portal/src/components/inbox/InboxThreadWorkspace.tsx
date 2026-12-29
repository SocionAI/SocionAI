"use client";

import type {
  InboxAiDraftDTO,
  InboxCapabilityMatrixItemDTO,
  InboxConversationDetailDTO,
  InboxItemDTO,
  InboxSavedReplyDTO,
  OrganizationMember,
} from "@socion/ts-types";
import { ConfirmDialog, StatusBadge } from "@socion/ui";
import React, { useState } from "react";

export interface InboxThreadWorkspaceProps {
  detail: InboxConversationDetailDTO | null;
  capability: InboxCapabilityMatrixItemDTO | null;
  members: OrganizationMember[];
  savedReplies: InboxSavedReplyDTO[];
  isSendingReply: boolean;
  isGeneratingAi: boolean;
  isAddingNote: boolean;
  onSendReply: (payload: {
    body_text: string;
    attachment_url?: string | null;
    require_approval: boolean;
    ai_draft_id?: string | null;
  }) => Promise<void>;
  onModerateItem: (itemId: string, action: string) => Promise<void>;
  onAddInternalNote: (payload: { body: string; mentioned_user_ids: string[] }) => Promise<void>;
  onGenerateAiAssist: (payload: {
    assist_action: string;
    tone?: string;
    target_language?: string;
    draft_input_text?: string;
  }) => Promise<InboxAiDraftDTO | void>;
  onCreateSavedReply?: (payload: {
    title: string;
    shortcut?: string;
    body_template: string;
  }) => Promise<void>;
  onDeleteSavedReply?: (replyId: string) => Promise<void>;
  onUpdateTranslationSettings?: (payload: {
    auto_translate_enabled: boolean;
    customer_language?: string | null;
    agent_language?: string;
  }) => Promise<void>;
}

export function InboxThreadWorkspace({
  detail,
  capability,
  members,
  savedReplies,
  isSendingReply,
  isGeneratingAi,
  isAddingNote,
  onSendReply,
  onModerateItem,
  onAddInternalNote,
  onGenerateAiAssist,
  onCreateSavedReply,
  onDeleteSavedReply,
  onUpdateTranslationSettings,
}: InboxThreadWorkspaceProps): React.ReactElement {
  const [showQrManager, setShowQrManager] = useState(false);
  const [qrTitle, setQrTitle] = useState("");
  const [qrShortcut, setQrShortcut] = useState("");
  const [qrBody, setQrBody] = useState("");
  const [composerMode, setComposerMode] = useState<"public" | "internal">("public");
  const [replyText, setReplyText] = useState("");
  const [attachmentUrl, setAttachmentUrl] = useState("");
  const [requireApproval, setRequireApproval] = useState(false);
  const [activeAiDraftId, setActiveAiDraftId] = useState<string | null>(null);

  const [noteBody, setNoteBody] = useState("");
  const [mentionedUserIds, setMentionedUserIds] = useState<string[]>([]);

  const [aiTone, setAiTone] = useState("PROFESSIONAL");
  const [aiTargetLang, setAiTargetLang] = useState("Spanish");

  const [confirmAction, setConfirmAction] = useState<{
    itemId: string;
    action: string;
    label: string;
  } | null>(null);

  if (!detail) {
    return (
      <section
        data-testid="inbox-thread-empty"
        className="flex min-h-[540px] flex-col items-center justify-center rounded-[8px] border border-dashed border-[var(--brand-ink)]/20 bg-white p-8 text-center dark:border-white/20 dark:bg-[#090D16]"
      >
        <p className="text-sm font-extrabold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
          Select a Conversation
        </p>
        <p className="mt-2 max-w-md text-xs opacity-75">
          Choose an interaction from the left queue to inspect customer history, add private team
          notes, generate AI reply drafts, or send verified channel replies.
        </p>
      </section>
    );
  }

  const isPinterest = detail.platform === "pinterest";
  const isDm = detail.interaction_type === "DIRECT_MESSAGE";
  const canReply =
    !isPinterest &&
    (detail.interaction_type === "REVIEW"
      ? capability?.supports_review_reply ?? true
      : isDm
        ? capability?.supports_direct_messages ?? false
        : capability?.supports_comment_reply ?? true);

  const missingScopes = capability?.missing_scopes || [];
  const windowExpired =
    detail.messaging_window_expires_at != null &&
    new Date(detail.messaging_window_expires_at).getTime() <= Date.now();

  const handleReplySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim() && !attachmentUrl.trim()) return;
    await onSendReply({
      body_text: replyText.trim(),
      attachment_url: attachmentUrl.trim() || null,
      require_approval: requireApproval,
      ai_draft_id: activeAiDraftId,
    });
    setReplyText("");
    setAttachmentUrl("");
    setActiveAiDraftId(null);
  };

  const handleNoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteBody.trim()) return;
    await onAddInternalNote({ body: noteBody.trim(), mentioned_user_ids: mentionedUserIds });
    setNoteBody("");
    setMentionedUserIds([]);
  };

  const toggleMention = (uid: string) => {
    setMentionedUserIds((prev) =>
      prev.includes(uid) ? prev.filter((id) => id !== uid) : [...prev, uid]
    );
  };

  const applySavedReply = (tpl: string) => {
    const cust = detail.primary_contact?.display_name || "there";
    const resolved = tpl
      .replace(/\{\{\s*customer_name\s*\}\}/gi, cust)
      .replace(/\{\{\s*platform\s*\}\}/gi, detail.platform);
    setReplyText(resolved);
    setComposerMode("public");
  };

  return (
    <section
      data-testid="inbox-thread-workspace"
      className="flex flex-col gap-3 rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-4 shadow-sm dark:border-white/15 dark:bg-[#090D16]"
    >
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded bg-[var(--brand-ink)] px-2 py-0.5 text-[10px] font-extrabold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]">
              {detail.platform}
            </span>
            <StatusBadge status={detail.status} />
            <StatusBadge status={detail.priority} />
            {detail.star_rating ? (
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-extrabold text-amber-900 dark:bg-amber-900/40 dark:text-amber-200">
                {detail.star_rating} ★ Review
              </span>
            ) : null}
          </div>
          <h3 className="mt-1.5 text-sm font-extrabold text-[var(--brand-ink)] dark:text-white">
            {detail.subject_title || detail.external_conversation_id}
          </h3>
          {detail.external_post_id && (
            <p className="text-[11px] opacity-70">Post/Video Ref: {detail.external_post_id}</p>
          )}
        </div>

        <div className="text-right text-[11px] opacity-80">
          {detail.messaging_window_expires_at && (
            <p
              className={`font-bold ${
                windowExpired
                  ? "text-red-600 dark:text-red-400"
                  : "text-emerald-700 dark:text-emerald-400"
              }`}
            >
              {windowExpired
                ? "24h Customer Window Expired"
                : `Window Open Until ${new Date(detail.messaging_window_expires_at).toLocaleString()}`}
            </p>
          )}
          {detail.sla_status !== "NONE" && (
            <p className="mt-0.5 font-semibold">SLA: {detail.sla_status}</p>
          )}
        </div>
      </div>

      {/* Platform Limitation & Missing Scope Notices */}
      {(isPinterest || missingScopes.length > 0 || (capability?.unsupported_reasons?.length ?? 0) > 0) && (
        <div
          data-testid="inbox-capability-notice"
          className="rounded-[6px] border border-amber-500/40 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-950 dark:bg-amber-950/30 dark:text-amber-200"
        >
          {missingScopes.length > 0 && (
            <p className="font-bold">Missing OAuth Scopes: {missingScopes.join(", ")}</p>
          )}
          {capability?.unsupported_reasons?.slice(0, 2).map((reason) => (
            <p key={reason}>{reason}</p>
          ))}
        </div>
      )}

      {/* Chronological External Timeline + Distinct Internal Notes */}
      <div
        data-testid="inbox-timeline"
        className="flex max-h-[380px] flex-col gap-2.5 overflow-y-auto pr-1"
      >
        {detail.items.map((item: InboxItemDTO) => {
          const isInbound = item.direction === "INBOUND";
          const isFailed = item.delivery_status === "FAILED";
          return (
            <div
              key={item.id}
              data-testid={`inbox-item-${item.id}`}
              className={`rounded-[8px] border p-3 text-xs ${
                isInbound
                  ? "mr-8 border-[var(--brand-ink)]/15 bg-[#F0FDFA]/40 dark:border-white/15 dark:bg-[#231D17]"
                  : "ml-8 border-emerald-600/30 bg-emerald-50/60 dark:border-emerald-500/30 dark:bg-emerald-950/25"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-extrabold">
                    {item.sender_name || (isInbound ? "Customer" : "Team Member")}
                  </span>
                  <span className="rounded bg-[var(--brand-ink)]/10 px-1.5 py-0.5 text-[10px] font-bold uppercase dark:bg-white/10">
                    {item.item_type}
                  </span>
                  <StatusBadge status={item.delivery_status} />
                </div>
                <span className="text-[10px] opacity-70">
                  {new Date(item.occurred_at).toLocaleString()}
                </span>
              </div>

              <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed">
                {item.body_text}
              </p>

              {isFailed && item.failure_reason && (
                <p className="mt-1.5 rounded bg-red-100 px-2 py-1 text-[11px] font-semibold text-red-900 dark:bg-red-950/60 dark:text-red-200">
                  Delivery Failed ({item.failure_code || "ERROR"}): {item.failure_reason}
                </p>
              )}

              {/* Supported Per-Item Moderation Buttons */}
              <div className="mt-2 flex flex-wrap gap-1.5">
                {capability?.supports_comment_hide && isInbound && (
                  <button
                    type="button"
                    onClick={() =>
                      void onModerateItem(item.id, item.is_hidden ? "unhide" : "hide")
                    }
                    className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 text-[10px] font-bold hover:bg-[var(--brand-ink)] hover:text-white dark:border-white/20"
                  >
                    {item.is_hidden ? "Unhide" : "Hide"}
                  </button>
                )}
                {capability?.supports_comment_delete &&
                  isInbound &&
                  item.delivery_status !== "DELETED" && (
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmAction({
                          itemId: item.id,
                          action: "delete_comment",
                          label: "Delete Comment",
                        })
                      }
                      className="rounded border border-red-600/40 px-2 py-0.5 text-[10px] font-bold text-red-700 hover:bg-red-600 hover:text-white dark:text-red-400"
                    >
                      Delete Comment
                    </button>
                  )}
                {detail.platform === "google_business_profile" &&
                  item.item_type === "REVIEW_REPLY" &&
                  item.delivery_status !== "DELETED" && (
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmAction({
                          itemId: item.id,
                          action: "delete_review_reply",
                          label: "Delete Owner Reply",
                        })
                      }
                      className="rounded border border-red-600/40 px-2 py-0.5 text-[10px] font-bold text-red-700 hover:bg-red-600 hover:text-white dark:text-red-400"
                    >
                      Delete Reply
                    </button>
                  )}
                {capability?.supports_manual_engagement && isInbound && (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        void onModerateItem(item.id, item.is_liked ? "unlike" : "like")
                      }
                      className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 text-[10px] font-bold dark:border-white/20"
                    >
                      {item.is_liked ? "Unlike" : "Like"}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void onModerateItem(item.id, item.is_reposted ? "unrepost" : "repost")
                      }
                      className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 text-[10px] font-bold dark:border-white/20"
                    >
                      {item.is_reposted ? "Unrepost" : "Repost"}
                    </button>
                  </>
                )}
              </div>
            </div>
          );
        })}

        {/* Private Internal Notes Section — Clearly Marked Never Sent */}
        {detail.internal_notes.map((note) => (
          <div
            key={note.id}
            data-testid={`inbox-internal-note-${note.id}`}
            className="rounded-[8px] border-2 border-amber-500/60 bg-amber-50 p-3 text-xs text-amber-950 dark:bg-amber-950/35 dark:text-amber-100"
          >
            <div className="flex items-center justify-between">
              <span className="rounded bg-amber-600 px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                Internal Note — Never Sent to Customer
              </span>
              <span className="text-[10px] opacity-80">
                {note.author_name || "Team Member"} •{" "}
                {new Date(note.created_at).toLocaleString()}
              </span>
            </div>
            <p className="mt-1.5 whitespace-pre-wrap">{note.body}</p>
          </div>
        ))}
      </div>

      {/* AI Creative Studio Draft Assistant (Draft-Only — Zero Auto-Send) */}
      <div className="rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/35 p-3 dark:border-white/15 dark:bg-[#221C16]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-extrabold uppercase tracking-wider">
            AI Reply Assistant (Human Review Required)
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            <select
              aria-label="AI Draft Tone"
              value={aiTone}
              onChange={(e) => setAiTone(e.target.value)}
              className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="PROFESSIONAL">Professional</option>
              <option value="FRIENDLY">Friendly</option>
              <option value="FORMAL">Formal</option>
              <option value="CONVERSATIONAL">Conversational</option>
            </select>
            <button
              type="button"
              data-testid="inbox-ai-draft-btn"
              disabled={isGeneratingAi}
              onClick={() =>
                void onGenerateAiAssist({ assist_action: "REPLY_DRAFT", tone: aiTone })
              }
              className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
            >
              {isGeneratingAi ? "Drafting..." : "Draft Reply"}
            </button>
            <button
              type="button"
              data-testid="inbox-ai-summarize-btn"
              disabled={isGeneratingAi}
              onClick={() => void onGenerateAiAssist({ assist_action: "SUMMARIZE" })}
              className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-[11px] font-bold hover:bg-[var(--brand-ink)] hover:text-white dark:border-white/25"
            >
              Summarize
            </button>
            <input
              type="text"
              value={aiTargetLang}
              onChange={(e) => setAiTargetLang(e.target.value)}
              aria-label="Target Translation Language"
              className="w-20 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
            />
            <button
              type="button"
              disabled={isGeneratingAi}
              onClick={() =>
                void onGenerateAiAssist({
                  assist_action: "TRANSLATE",
                  target_language: aiTargetLang,
                  draft_input_text: replyText || undefined,
                })
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-[11px] font-bold hover:bg-[var(--brand-ink)] hover:text-white dark:border-white/25"
            >
              Translate
            </button>
            {onUpdateTranslationSettings && (
              <label className="ml-1 inline-flex items-center gap-1 rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[10px] font-bold dark:border-white/20">
                <input
                  type="checkbox"
                  checked={Boolean(detail.auto_translate_enabled)}
                  onChange={(e) =>
                    void onUpdateTranslationSettings({
                      auto_translate_enabled: e.target.checked,
                      customer_language: aiTargetLang || null,
                      agent_language: "en",
                    })
                  }
                />
                Auto-Translate
              </label>
            )}
          </div>
        </div>

        {detail.ai_drafts.length > 0 && (
          <div className="mt-2 space-y-1.5">
            {detail.ai_drafts.slice(0, 2).map((draft) => (
              <div
                key={draft.id}
                data-testid={`inbox-ai-draft-${draft.id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--brand-ink)]/15 bg-white p-2 text-xs dark:border-white/15 dark:bg-[#090D16]"
              >
                <div className="flex-1">
                  <span className="mr-2 rounded bg-[var(--brand-primary)]/15 px-1.5 py-0.5 text-[10px] font-bold text-[var(--brand-primary)]">
                    {draft.assist_action} ({draft.status})
                  </span>
                  <span>{draft.draft_text}</span>
                </div>
                {draft.assist_action !== "SUMMARIZE" && (
                  <button
                    type="button"
                    data-testid={`inbox-insert-draft-${draft.id}`}
                    onClick={() => {
                      setReplyText(draft.draft_text);
                      setActiveAiDraftId(draft.id);
                      setComposerMode("public");
                    }}
                    className="rounded-[6px] bg-[var(--brand-primary)] px-2.5 py-1 text-[11px] font-bold text-white"
                  >
                    Insert into Reply Box
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Dual Composer: Public Reply vs Strictly Internal Note */}
      <div className="border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
        <div className="mb-2 flex items-center gap-2">
          <button
            type="button"
            data-testid="inbox-mode-public-btn"
            onClick={() => setComposerMode("public")}
            className={`rounded-[6px] px-3 py-1 text-xs font-bold ${
              composerMode === "public"
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
            }`}
          >
            Public / Customer Reply
          </button>
          <button
            type="button"
            data-testid="inbox-mode-internal-btn"
            onClick={() => setComposerMode("internal")}
            className={`rounded-[6px] px-3 py-1 text-xs font-bold ${
              composerMode === "internal"
                ? "bg-amber-600 text-white"
                : "bg-amber-100 text-amber-950 dark:bg-amber-950/50 dark:text-amber-200"
            }`}
          >
            Private Internal Note (Team Only)
          </button>
        </div>

        {composerMode === "public" ? (
          <form onSubmit={(e) => void handleReplySubmit(e)} className="space-y-2">
            {!canReply ? (
              <div className="rounded border border-red-500/30 bg-red-50 p-3 text-xs font-semibold text-red-900 dark:bg-red-950/30 dark:text-red-200">
                Direct outbound replies are unavailable on {detail.platform} under the current
                API capability or account permissions. Use Internal Notes to collaborate instead.
              </div>
            ) : (
              <>
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-bold opacity-70">Quick Replies (type /):</span>
                      {savedReplies.map((sr) => (
                        <button
                          key={sr.id}
                          type="button"
                          onClick={() => applySavedReply(sr.body_template)}
                          className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 font-semibold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
                        >
                          {sr.shortcut ? `/${sr.shortcut.replace(/^\//, "")}` : sr.title}
                        </button>
                      ))}
                    </div>
                    {(onCreateSavedReply || onDeleteSavedReply) && (
                      <button
                        type="button"
                        onClick={() => setShowQrManager((v) => !v)}
                        className="text-[10px] font-bold text-[var(--brand-primary)] underline"
                      >
                        {showQrManager ? "Hide Manager" : "Manage"}
                      </button>
                    )}
                  </div>

                  {showQrManager && (
                    <div className="space-y-2 rounded-[6px] border border-[var(--brand-ink)]/15 bg-[#F8FAFC] p-2.5 text-[11px] dark:border-white/15 dark:bg-[#0F172A]">
                      {onCreateSavedReply && (
                        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-4">
                          <input
                            type="text"
                            value={qrTitle}
                            onChange={(e) => setQrTitle(e.target.value)}
                            placeholder="Title (e.g. Pricing)"
                            className="rounded border px-2 py-1 text-[11px] dark:bg-[#1E293B]"
                          />
                          <input
                            type="text"
                            value={qrShortcut}
                            onChange={(e) => setQrShortcut(e.target.value)}
                            placeholder="Shortcut (e.g. pricing)"
                            className="rounded border px-2 py-1 text-[11px] dark:bg-[#1E293B]"
                          />
                          <input
                            type="text"
                            value={qrBody}
                            onChange={(e) => setQrBody(e.target.value)}
                            placeholder="Reply template text..."
                            className="rounded border px-2 py-1 text-[11px] dark:bg-[#1E293B]"
                          />
                          <button
                            type="button"
                            onClick={() => {
                              if (!qrTitle.trim() || !qrBody.trim()) return;
                              void onCreateSavedReply({
                                title: qrTitle.trim(),
                                shortcut: qrShortcut.trim() || undefined,
                                body_template: qrBody.trim(),
                              }).then(() => {
                                setQrTitle("");
                                setQrShortcut("");
                                setQrBody("");
                              });
                            }}
                            className="rounded bg-[var(--brand-primary)] px-2 py-1 font-bold text-white"
                          >
                            + Save Reply
                          </button>
                        </div>
                      )}
                      {savedReplies.length > 0 && onDeleteSavedReply && (
                        <div className="max-h-28 space-y-1 overflow-y-auto">
                          {savedReplies.map((sr) => (
                            <div
                              key={sr.id}
                              className="flex items-center justify-between gap-2 rounded bg-white px-2 py-1 dark:bg-[#1E293B]"
                            >
                              <span className="truncate">
                                <strong>{sr.title}</strong>
                                {sr.shortcut ? ` (/${sr.shortcut.replace(/^\//, "")})` : ""}
                              </span>
                              <button
                                type="button"
                                onClick={() => void onDeleteSavedReply(sr.id)}
                                className="text-[10px] font-bold text-red-600"
                              >
                                Delete
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {replyText.startsWith("/") && savedReplies.length > 0 && (() => {
                    const q = replyText.slice(1).toLowerCase();
                    const matches = savedReplies.filter(
                      (sr) =>
                        (sr.shortcut ?? "").toLowerCase().includes(q) ||
                        sr.title.toLowerCase().includes(q)
                    );
                    if (matches.length === 0) return null;
                    return (
                      <div
                        data-testid="inbox-slash-command-menu"
                        className="max-h-36 overflow-y-auto rounded-[6px] border border-[var(--brand-primary)]/40 bg-white p-1 text-xs shadow-sm dark:bg-[#1E293B]"
                      >
                        {matches.map((sr) => (
                          <button
                            key={sr.id}
                            type="button"
                            onClick={() => applySavedReply(sr.body_template)}
                            className="flex w-full items-center justify-between rounded px-2 py-1.5 text-left hover:bg-[#F0FDFA] dark:hover:bg-slate-700"
                          >
                            <span className="font-bold">
                              /{(sr.shortcut || sr.title).replace(/^\//, "")}
                            </span>
                            <span className="ml-2 truncate text-[11px] opacity-70">
                              {sr.body_template}
                            </span>
                          </button>
                        ))}
                      </div>
                    );
                  })()}
                </div>

                <textarea
                  rows={3}
                  data-testid="inbox-reply-textarea"
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder={`Write customer reply for ${detail.platform}...`}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white p-2.5 text-xs text-[var(--brand-ink)] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
                />

                {capability?.supports_attachments && (
                  <input
                    type="url"
                    value={attachmentUrl}
                    onChange={(e) => setAttachmentUrl(e.target.value)}
                    placeholder="Optional HTTPS attachment image URL (SSRF-validated)..."
                    className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                  />
                )}

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label className="flex items-center gap-1.5 text-xs font-semibold">
                    <input
                      type="checkbox"
                      checked={requireApproval}
                      onChange={(e) => setRequireApproval(e.target.checked)}
                    />
                    Route through Content Approval Workflow before sending
                  </label>
                  <button
                    type="submit"
                    data-testid="inbox-send-reply-btn"
                    disabled={isSendingReply || (!replyText.trim() && !attachmentUrl.trim())}
                    className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#b81b00] disabled:opacity-50"
                  >
                    {isSendingReply
                      ? "Sending..."
                      : requireApproval
                        ? "Queue for Approval"
                        : "Send Reply"}
                  </button>
                </div>
              </>
            )}
          </form>
        ) : (
          <form onSubmit={(e) => void handleNoteSubmit(e)} className="space-y-2">
            <div className="rounded border border-amber-500/50 bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
              Internal Note Mode: Saved exclusively to your team workspace. Never transmitted to{" "}
              {detail.platform}.
            </div>
            <textarea
              rows={3}
              data-testid="inbox-internal-note-textarea"
              value={noteBody}
              onChange={(e) => setNoteBody(e.target.value)}
              placeholder="Write private note for teammates..."
              className="w-full rounded-[6px] border-2 border-amber-500/60 bg-amber-50/40 p-2.5 text-xs text-[var(--brand-ink)] dark:bg-amber-950/20 dark:text-white"
            />
            {members.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="font-bold opacity-75">@Mention teammate:</span>
                {members.slice(0, 8).map((m) => {
                  const selected = mentionedUserIds.includes(m.user_id);
                  return (
                    <button
                      key={m.user_id}
                      type="button"
                      onClick={() => toggleMention(m.user_id)}
                      className={`rounded px-2 py-0.5 font-semibold ${
                        selected
                          ? "bg-amber-600 text-white"
                          : "border border-[var(--brand-ink)]/20 dark:border-white/20"
                      }`}
                    >
                      @{m.user_full_name || m.user_email}
                    </button>
                  );
                })}
              </div>
            )}
            <div className="flex justify-end">
              <button
                type="submit"
                data-testid="inbox-save-note-btn"
                disabled={isAddingNote || !noteBody.trim()}
                className="rounded-[6px] bg-amber-600 px-4 py-1.5 text-xs font-bold uppercase text-white hover:bg-amber-700 disabled:opacity-50"
              >
                {isAddingNote ? "Saving..." : "Save Private Note"}
              </button>
            </div>
          </form>
        )}
      </div>

      <ConfirmDialog
        open={confirmAction !== null}
        title={confirmAction?.label || "Confirm Action"}
        description="This moderation action modifies the interaction on the external connected social platform. Are you sure you want to proceed?"
        destructive
        onCancel={() => setConfirmAction(null)}
        onConfirm={() => {
          if (confirmAction) {
            void onModerateItem(confirmAction.itemId, confirmAction.action);
            setConfirmAction(null);
          }
        }}
      />
    </section>
  );
}
