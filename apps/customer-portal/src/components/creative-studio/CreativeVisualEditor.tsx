"use client";

import type {
  BrandAssetDTO,
  CampaignSummary,
  CreativeCanvasData,
  CreativeCanvasElement,
  CreativeCanvasElementType,
  CreativeDocumentDTO,
  CreativeDocumentVersionDTO,
  CreativeExportDTO,
  PlatformFormatSpecDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { Download, Send, Upload } from "lucide-react";
import React, { useCallback, useEffect, useRef, useState } from "react";

interface CreativeVisualEditorProps {
  accessToken: string | null;
  activeOrgId: string | null;
  document: CreativeDocumentDTO | null;
  brandAssets: BrandAssetDTO[];
  formats: PlatformFormatSpecDTO[];
  campaigns: CampaignSummary[];
  onDocumentUpdated: (doc: CreativeDocumentDTO) => void;
  onRefreshStudio: () => Promise<void>;
}

const FONT_OPTIONS = [
  "Inter, sans-serif",
  "Georgia, serif",
  "Roboto, sans-serif",
  "Playfair Display, serif",
  "Arial, sans-serif",
  "Courier New, monospace",
];

function createEmptyCanvas(width: number, height: number): CreativeCanvasData {
  return {
    schema_version: 1,
    width,
    height,
    background: { type: "solid", color: "#F8FAFC", image_url: null },
    grid: { enabled: true, size: 20, snap: true },
    safe_margins: {
      top: Math.round(height * 0.08),
      right: Math.round(width * 0.08),
      bottom: Math.round(height * 0.08),
      left: Math.round(width * 0.08),
    },
    elements: [],
  };
}

export function CreativeVisualEditor({
  accessToken,
  activeOrgId,
  document: doc,
  brandAssets,
  formats,
  campaigns,
  onDocumentUpdated,
  onRefreshStudio,
}: CreativeVisualEditorProps): React.ReactElement {
  const authOpts = { accessToken, organizationId: activeOrgId };
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imageCacheRef = useRef<Map<string, HTMLImageElement>>(new Map());

  const [canvasData, setCanvasData] = useState<CreativeCanvasData>(() =>
    doc?.canvas_json ? structuredClone(doc.canvas_json) : createEmptyCanvas(1080, 1080)
  );
  const [title, setTitle] = useState<string>(doc?.title ?? "Untitled Creative");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showGrid, setShowGrid] = useState<boolean>(true);
  const [showSafeMargins, setShowSafeMargins] = useState<boolean>(true);
  const [undoStack, setUndoStack] = useState<CreativeCanvasData[]>([]);
  const [redoStack, setRedoStack] = useState<CreativeCanvasData[]>([]);
  const [dragState, setDragState] = useState<{
    id: string;
    startX: number;
    startY: number;
    origX: number;
    origY: number;
  } | null>(null);

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Sub-modals / drawers
  const [exportFormat, setExportFormat] = useState<"PNG" | "JPEG" | "WEBP" | "SVG" | "PDF">("PNG");
  const [transparentBg, setTransparentBg] = useState(false);
  const [stageToPublishing, setStageToPublishing] = useState(true);
  const [lastExport, setLastExport] = useState<CreativeExportDTO | null>(null);

  const [adaptFormatKey, setAdaptFormatKey] = useState<string>("INSTAGRAM_STORY");
  const [adaptedList, setAdaptedList] = useState<CreativeDocumentDTO[]>([]);
  const [versions, setVersions] = useState<CreativeDocumentVersionDTO[]>([]);
  const [templateName, setTemplateName] = useState<string>("");
  const [attachCampaignId, setAttachCampaignId] = useState<string>("");

  useEffect(() => {
    if (doc) {
      setCanvasData(structuredClone(doc.canvas_json || createEmptyCanvas(doc.width, doc.height)));
      setTitle(doc.title);
      setSelectedId(doc.canvas_json?.elements?.[0]?.id ?? null);
      setUndoStack([]);
      setRedoStack([]);
      setAdaptedList([]);
    }
  }, [doc]);

  const commitCanvas = useCallback(
    (next: CreativeCanvasData, recordUndo = true) => {
      if (recordUndo) {
        setUndoStack((prev) => [...prev.slice(-24), structuredClone(canvasData)]);
        setRedoStack([]);
      }
      setCanvasData(next);
    },
    [canvasData]
  );

  const handleUndo = (): void => {
    const prev = undoStack[undoStack.length - 1];
    if (!prev) return;
    setRedoStack((r) => [...r, structuredClone(canvasData)]);
    setUndoStack((u) => u.slice(0, -1));
    setCanvasData(prev);
  };

  const handleRedo = (): void => {
    const next = redoStack[redoStack.length - 1];
    if (!next) return;
    setUndoStack((u) => [...u, structuredClone(canvasData)]);
    setRedoStack((r) => r.slice(0, -1));
    setCanvasData(next);
  };

  // Render live HTML5 Canvas
  const drawCanvas = useCallback(
    (includeGuides: boolean) => {
      const el = canvasRef.current;
      if (!el) return;
      const ctx = el.getContext("2d");
      if (!ctx) return;

      const cw = canvasData.width || 1080;
      const ch = canvasData.height || 1080;
      if (el.width !== cw || el.height !== ch) {
        el.width = cw;
        el.height = ch;
      }

      ctx.clearRect(0, 0, cw, ch);
      if (!(transparentBg && exportFormat === "PNG" && !includeGuides)) {
        ctx.fillStyle = canvasData.background?.color || "#FFFFFF";
        ctx.fillRect(0, 0, cw, ch);
      }

      if (includeGuides && showGrid && canvasData.grid?.enabled) {
        const step = Math.max(16, canvasData.grid.size || 20);
        ctx.save();
        ctx.strokeStyle = "rgba(148, 163, 184, 0.22)";
        ctx.lineWidth = 1;
        for (let gx = step; gx < cw; gx += step) {
          ctx.beginPath();
          ctx.moveTo(gx, 0);
          ctx.lineTo(gx, ch);
          ctx.stroke();
        }
        for (let gy = step; gy < ch; gy += step) {
          ctx.beginPath();
          ctx.moveTo(0, gy);
          ctx.lineTo(cw, gy);
          ctx.stroke();
        }
        ctx.restore();
      }

      const sorted = [...(canvasData.elements || [])].sort(
        (a, b) => (a.z_index ?? 0) - (b.z_index ?? 0)
      );

      for (const item of sorted) {
        if (!item.visible) continue;
        ctx.save();
        ctx.globalAlpha = Math.max(0, Math.min(1, item.opacity ?? 1));

        if (item.type === "shape" || item.type === "overlay") {
          ctx.fillStyle = item.fill_color || "#0F766E";
          const r = item.border_radius ?? 0;
          ctx.beginPath();
          ctx.roundRect(item.x, item.y, item.width, item.height, r);
          ctx.fill();
        } else if (item.type === "border") {
          ctx.strokeStyle = item.border_color || "#0F172A";
          ctx.lineWidth = item.border_width ?? 4;
          ctx.strokeRect(item.x, item.y, item.width, item.height);
        } else if (item.type === "image" || item.type === "logo") {
          const url = item.asset_url;
          const cached = url ? imageCacheRef.current.get(url) : undefined;
          if (cached && cached.complete && cached.naturalWidth > 0) {
            const sx = item.crop_x ?? 0;
            const sy = item.crop_y ?? 0;
            const sw = item.crop_w && item.crop_w > 0 ? item.crop_w : cached.naturalWidth;
            const sh = item.crop_h && item.crop_h > 0 ? item.crop_h : cached.naturalHeight;
            ctx.drawImage(cached, sx, sy, sw, sh, item.x, item.y, item.width, item.height);
          } else {
            ctx.fillStyle = item.placeholder_color || "#E2E8F0";
            ctx.fillRect(item.x, item.y, item.width, item.height);
            ctx.strokeStyle = "#64748B";
            ctx.lineWidth = 2;
            ctx.strokeRect(item.x, item.y, item.width, item.height);
            ctx.fillStyle = "#0F172A";
            ctx.font = "600 18px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(
              item.label || item.name || item.type.toUpperCase(),
              item.x + item.width / 2,
              item.y + item.height / 2 + 6
            );
            if (url && !imageCacheRef.current.has(url)) {
              const img = new window.Image();
              img.crossOrigin = "anonymous";
              img.onload = () => drawCanvas(true);
              img.src = url;
              imageCacheRef.current.set(url, img);
            }
          }
        } else {
          // text, headline, cta
          const fsize = item.font_size || 28;
          const fweight = item.font_weight || "400";
          const ffamily = item.font_family || "Inter, sans-serif";
          ctx.font = `${fweight} ${fsize}px ${ffamily}`;
          ctx.fillStyle = item.color || "#0F172A";
          const align = item.text_align || "left";
          ctx.textAlign = align;
          const tx =
            align === "center"
              ? item.x + item.width / 2
              : align === "right"
                ? item.x + item.width
                : item.x;
          const words = (item.text || "").split(/\s+/);
          let line = "";
          let ly = item.y + fsize;
          const lineH = fsize * 1.25;
          for (const word of words) {
            const candidate = line ? `${line} ${word}` : word;
            if (ctx.measureText(candidate).width > item.width && line) {
              ctx.fillText(line, tx, ly);
              line = word;
              ly += lineH;
            } else {
              line = candidate;
            }
          }
          if (line) ctx.fillText(line, tx, ly);
        }

        if (includeGuides && item.id === selectedId) {
          ctx.globalAlpha = 1;
          ctx.strokeStyle = "#0F766E";
          ctx.lineWidth = 3;
          ctx.setLineDash([8, 4]);
          ctx.strokeRect(item.x - 2, item.y - 2, item.width + 4, item.height + 4);
        }
        ctx.restore();
      }

      if (includeGuides && showSafeMargins && canvasData.safe_margins) {
        const sm = canvasData.safe_margins;
        ctx.save();
        ctx.strokeStyle = "rgba(227, 34, 0, 0.45)";
        ctx.lineWidth = 2;
        ctx.setLineDash([10, 6]);
        ctx.strokeRect(sm.left, sm.top, cw - sm.left - sm.right, ch - sm.top - sm.bottom);
        ctx.restore();
      }
    },
    [canvasData, exportFormat, selectedId, showGrid, showSafeMargins, transparentBg]
  );

  useEffect(() => {
    drawCanvas(true);
  }, [drawCanvas]);

  const selectedElement =
    canvasData.elements.find((e) => e.id === selectedId) ?? null;

  const updateSelected = (patch: Partial<CreativeCanvasElement>): void => {
    if (!selectedId) return;
    const next = {
      ...canvasData,
      elements: canvasData.elements.map((el) =>
        el.id === selectedId ? { ...el, ...patch } : el
      ),
    };
    commitCanvas(next);
  };

  const addElement = (type: CreativeCanvasElementType, extra?: Partial<CreativeCanvasElement>): void => {
    const cw = canvasData.width || 1080;
    const ch = canvasData.height || 1080;
    const maxZ = canvasData.elements.reduce((m, e) => Math.max(m, e.z_index || 0), 0);
    const id = `el_${Math.random().toString(36).slice(2, 10)}`;
    const base: CreativeCanvasElement = {
      id,
      type,
      name: `${type.toUpperCase()} Layer`,
      x: Math.round(cw * 0.15),
      y: Math.round(ch * 0.25),
      width: Math.round(cw * 0.5),
      height: type === "shape" || type === "overlay" || type === "border" ? 160 : 90,
      opacity: type === "overlay" ? 0.35 : 1,
      z_index: maxZ + 1,
      visible: true,
      locked: false,
      ...(type === "text" || type === "headline" || type === "cta"
        ? {
            text: type === "headline" ? "Bold Brand Headline" : type === "cta" ? "Shop Now" : "Supporting copy text",
            font_family: "Inter, sans-serif",
            font_size: type === "headline" ? 48 : 26,
            font_weight: type === "headline" || type === "cta" ? "700" : "400",
            text_align: "left" as const,
            color: "#0F172A",
          }
        : {}),
      ...(type === "shape" || type === "overlay"
        ? { fill_color: "#0F766E", border_radius: 8 }
        : {}),
      ...(type === "border"
        ? { border_color: "#0F172A", border_width: 6 }
        : {}),
      ...extra,
    };
    commitCanvas({ ...canvasData, elements: [...canvasData.elements, base] });
    setSelectedId(id);
  };

  const moveLayer = (delta: number): void => {
    if (!selectedElement) return;
    const next = {
      ...canvasData,
      elements: canvasData.elements.map((el) =>
        el.id === selectedElement.id
          ? { ...el, z_index: Math.max(0, (el.z_index || 0) + delta) }
          : el
      ),
    };
    commitCanvas(next);
  };

  const deleteSelected = (): void => {
    if (!selectedId) return;
    const remaining = canvasData.elements.filter((e) => e.id !== selectedId);
    commitCanvas({ ...canvasData, elements: remaining });
    setSelectedId(remaining[0]?.id ?? null);
  };

  // Pointer drag support on the Canvas
  const toCanvasCoords = (e: React.PointerEvent<HTMLCanvasElement>): { x: number; y: number } => {
    const rect = e.currentTarget.getBoundingClientRect();
    const scaleX = (canvasData.width || 1080) / Math.max(1, rect.width);
    const scaleY = (canvasData.height || 1080) / Math.max(1, rect.height);
    return {
      x: (e.clientX - rect.left) * scaleX,
      y: (e.clientY - rect.top) * scaleY,
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>): void => {
    const pt = toCanvasCoords(e);
    const hit = [...canvasData.elements]
      .sort((a, b) => (b.z_index ?? 0) - (a.z_index ?? 0))
      .find(
        (el) =>
          el.visible &&
          pt.x >= el.x &&
          pt.x <= el.x + el.width &&
          pt.y >= el.y &&
          pt.y <= el.y + el.height
      );
    if (hit) {
      setSelectedId(hit.id);
      if (!hit.locked) {
        setDragState({ id: hit.id, startX: pt.x, startY: pt.y, origX: hit.x, origY: hit.y });
      }
    } else {
      setSelectedId(null);
    }
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>): void => {
    if (!dragState) return;
    const pt = toCanvasCoords(e);
    let nx = Math.round(dragState.origX + (pt.x - dragState.startX));
    let ny = Math.round(dragState.origY + (pt.y - dragState.startY));
    if (canvasData.grid?.snap) {
      const g = Math.max(5, canvasData.grid.size || 20);
      nx = Math.round(nx / g) * g;
      ny = Math.round(ny / g) * g;
    }
    setCanvasData((prev) => ({
      ...prev,
      elements: prev.elements.map((el) =>
        el.id === dragState.id ? { ...el, x: nx, y: ny } : el
      ),
    }));
  };

  const handlePointerUp = (): void => {
    if (dragState) {
      setDragState(null);
    }
  };

  const handleSaveDocument = async (): Promise<void> => {
    if (!doc) return;
    setBusy(true);
    setNotice(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<CreativeDocumentDTO>(
        `/api/v1/creative-studio/documents/${doc.id}`,
        {
          method: "PATCH",
          ...authOpts,
          body: {
            title: title.trim() || doc.title,
            width: canvasData.width,
            height: canvasData.height,
            canvas_json: canvasData,
            needs_manual_review: false,
            change_summary: "Saved from Visual Design Editor",
          },
        }
      );
      onDocumentUpdated(res.data);
      setNotice(`Saved creative '${res.data.title}' (v${res.data.current_version_number}).`);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save creative.");
    } finally {
      setBusy(false);
    }
  };

  const handleLoadVersions = async (): Promise<void> => {
    if (!doc) return;
    try {
      const res = await apiRequest<CreativeDocumentVersionDTO[]>(
        `/api/v1/creative-studio/documents/${doc.id}/versions`,
        authOpts
      );
      setVersions(res.data);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to load version history.");
    }
  };

  const handleRestoreVersion = async (ver: number): Promise<void> => {
    if (!doc) return;
    setBusy(true);
    try {
      const res = await apiRequest<CreativeDocumentDTO>(
        `/api/v1/creative-studio/documents/${doc.id}/restore/${ver}`,
        { method: "POST", ...authOpts }
      );
      onDocumentUpdated(res.data);
      setNotice(`Restored version v${ver} into v${res.data.current_version_number}.`);
      await handleLoadVersions();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to restore version.");
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (): Promise<void> => {
    if (!doc) return;
    setBusy(true);
    setNotice(null);
    setErrorMsg(null);
    try {
      let clientBase64: string | null = null;
      if (exportFormat === "PNG" || exportFormat === "JPEG" || exportFormat === "WEBP") {
        drawCanvas(false);
        const el = canvasRef.current;
        if (el && typeof el.toDataURL === "function") {
          const mime =
            exportFormat === "JPEG"
              ? "image/jpeg"
              : exportFormat === "WEBP"
                ? "image/webp"
                : "image/png";
          try {
            const dataUrl = el.toDataURL(mime, 0.92);
            if (dataUrl.startsWith(`data:${mime}`)) {
              clientBase64 = dataUrl;
            }
          } catch {
            // Tainted canvas fallback handled cleanly for PNG; JPEG/WEBP surfaces honest error if tainted
          }
        }
        drawCanvas(true);
      }

      const res = await apiRequest<CreativeExportDTO>(
        `/api/v1/creative-studio/documents/${doc.id}/export`,
        {
          method: "POST",
          ...authOpts,
          body: {
            export_format: exportFormat,
            width: canvasData.width,
            height: canvasData.height,
            transparent_background: transparentBg,
            quality: 92,
            client_rendered_base64: clientBase64,
            stage_for_publishing: stageToPublishing,
          },
        }
      );
      setLastExport(res.data);
      setNotice(
        `Exported ${res.data.export_format} (${res.data.width}x${res.data.height}, ${res.data.file_size_bytes} bytes).`
      );
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to export creative.");
    } finally {
      setBusy(false);
    }
  };

  const handleAdaptFormat = async (): Promise<void> => {
    if (!doc) return;
    const spec = formats.find((f) => f.format_key === adaptFormatKey);
    if (!spec) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<CreativeDocumentDTO[]>(
        `/api/v1/creative-studio/documents/${doc.id}/adapt`,
        {
          method: "POST",
          ...authOpts,
          body: {
            targets: [
              {
                format_preset: spec.format_key,
                target_platform: spec.platform,
                width: spec.width,
                height: spec.height,
              },
            ],
          },
        }
      );
      setAdaptedList(res.data);
      setNotice(
        `Created ${res.data.length} multi-platform adaptation(s). Review layout before approving.`
      );
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to adapt creative.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitApproval = async (): Promise<void> => {
    if (!doc) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/approvals/instances/submit", {
        method: "POST",
        ...authOpts,
        body: {
          target_type: "CREATIVE_DOCUMENT",
          channel_entity_id: doc.id,
          submission_notes: `Creative Studio submission: ${title} (v${doc.current_version_number})`,
        },
      });
      setNotice("Submitted creative document to Approval Workflow.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit for approval.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAsTemplate = async (): Promise<void> => {
    if (!doc || !templateName.trim()) return;
    setBusy(true);
    try {
      await apiRequest(
        `/api/v1/creative-studio/documents/${doc.id}/save-as-template?name=${encodeURIComponent(
          templateName.trim()
        )}`,
        { method: "POST", ...authOpts }
      );
      setTemplateName("");
      setNotice("Saved design as reusable tenant template.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save template.");
    } finally {
      setBusy(false);
    }
  };

  const handleAttachCampaign = async (): Promise<void> => {
    if (!doc || !attachCampaignId) return;
    setBusy(true);
    try {
      await apiRequest(`/api/v1/creative-studio/documents/${doc.id}/attach-campaign`, {
        method: "POST",
        ...authOpts,
        body: { campaign_id: attachCampaignId },
      });
      setNotice("Attached creative document to campaign.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to attach to campaign.");
    } finally {
      setBusy(false);
    }
  };

  if (!doc) {
    return (
      <PulseCard title="Visual Design Editor"
        hint={{
          what: "Displays and manages visual design editor controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes visual design editor governance and day-to-day workflow execution.",
        }}
      >
        <p className="text-sm text-[#4A433B] dark:text-neutral-300">
          Select an existing Creative Document, duplicate a Design Template, or run the AI Creative Wizard to open the interactive Visual Design Editor.
        </p>
      </PulseCard>
    );
  }

  return (
    <div className="space-y-4">
      {notice && (
        <div className="rounded-md bg-emerald-50 p-3 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {notice}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-md bg-red-50 p-3 text-xs font-medium text-red-900 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}
      {doc.needs_manual_review && (
        <div className="rounded-md border border-[#F59E0B] bg-[#FFF7ED] p-3 text-xs font-medium text-[var(--brand-ink)]">
          <strong>Manual Review Required:</strong>{" "}
          {doc.adaptation_warnings_json?.join(" ") ||
            "This adapted creative requires visual inspection and saving before approval."}
        </div>
      )}

      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-black/10 bg-white p-3 dark:border-white/15 dark:bg-[#090D16]">
        <div className="flex flex-wrap items-center gap-2">
          <input
            aria-label="Creative document title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="min-h-10 rounded-md border border-black/15 px-3 py-1.5 text-sm font-bold dark:border-white/20 dark:bg-[var(--brand-ink)]"
          />
          <StatusBadge status={doc.approval_status} />
          <span className="text-xs text-[#4A433B] dark:text-neutral-400">
            v{doc.current_version_number} · {canvasData.width}×{canvasData.height} ({doc.target_platform})
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleUndo}
            disabled={undoStack.length === 0}
            className="min-h-10 rounded-md border border-black/15 px-3 text-xs font-bold disabled:opacity-40 dark:border-white/20"
          >
            Undo
          </button>
          <button
            type="button"
            onClick={handleRedo}
            disabled={redoStack.length === 0}
            className="min-h-10 rounded-md border border-black/15 px-3 text-xs font-bold disabled:opacity-40 dark:border-white/20"
          >
            Redo
          </button>
          <button
            type="button"
            onClick={() => setShowGrid((g) => !g)}
            className="min-h-10 rounded-md border border-black/15 px-3 text-xs font-bold dark:border-white/20"
          >
            {showGrid ? "Hide Grid" : "Show Grid"}
          </button>
          <button
            type="button"
            onClick={() => setShowSafeMargins((s) => !s)}
            className="min-h-10 rounded-md border border-black/15 px-3 text-xs font-bold dark:border-white/20"
          >
            {showSafeMargins ? "Hide Safe Zone" : "Safe Zone"}
          </button>
          <Button
            loading={busy}
            loadingLabel="Saving"
            onClick={() => void handleSaveDocument()}
            icon={<Upload />}
            size="sm"
          >
            Save Design
          </Button>
          <Button
            loading={busy}
            loadingLabel="Submitting"
            onClick={() => void handleSubmitApproval()}
            icon={<Send />}
            variant="dark"
            size="sm"
          >
            Submit Approval
          </Button>
        </div>
      </div>

      {/* Main 3-Column Desktop Workspace (stacks responsively on tablet/mobile) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Palette: Add Elements & Layers */}
        <div className="space-y-4 lg:col-span-3">
          <PulseCard title="Add Elements"
        hint={{
          what: "Displays and manages add elements controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes add elements governance and day-to-day workflow execution.",
        }}
      >
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => addElement("headline")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + Headline
              </button>
              <button
                type="button"
                onClick={() => addElement("text")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + Body Text
              </button>
              <button
                type="button"
                onClick={() => addElement("cta")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + CTA Text
              </button>
              <button
                type="button"
                onClick={() => addElement("shape")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + Shape
              </button>
              <button
                type="button"
                onClick={() => addElement("border")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + Border
              </button>
              <button
                type="button"
                onClick={() => addElement("overlay")}
                className="min-h-10 rounded border border-black/15 px-2 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                + Overlay
              </button>
            </div>
            <div className="mt-3 space-y-2">
              <label className="block text-xs font-bold">Insert Brand Asset / Logo</label>
              <select
                aria-label="Insert brand asset"
                defaultValue=""
                onChange={(e) => {
                  const found = brandAssets.find((b) => b.id === e.target.value);
                  if (found) {
                    const isLogo = found.category.includes("LOGO");
                    addElement(isLogo ? "logo" : "image", {
                      name: found.name,
                      label: found.name,
                      brand_asset_id: found.id,
                      asset_url: found.signed_preview_url,
                      width: isLogo ? 180 : 360,
                      height: isLogo ? 90 : 360,
                    });
                  }
                  e.target.value = "";
                }}
                className="min-h-10 w-full rounded border border-black/15 px-2 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                <option value="">Choose from Brand Library...</option>
                {brandAssets.map((ba) => (
                  <option key={ba.id} value={ba.id}>
                    {ba.name} ({ba.category})
                  </option>
                ))}
              </select>
            </div>
          </PulseCard>

          <PulseCard title="Layers"
        hint={{
          what: "Displays and manages layers controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes layers governance and day-to-day workflow execution.",
        }}
      >
            <div className="max-h-64 space-y-1.5 overflow-y-auto">
              {[...canvasData.elements]
                .sort((a, b) => (b.z_index ?? 0) - (a.z_index ?? 0))
                .map((el) => (
                  <div
                    key={el.id}
                    className={`flex items-center justify-between rounded border px-2 py-1.5 text-xs ${
                      el.id === selectedId
                        ? "border-[var(--brand-primary)] bg-[#F0FDFA] dark:bg-[#1E293B]"
                        : "border-black/10 dark:border-white/10"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedId(el.id)}
                      className="flex-1 truncate text-left font-medium"
                    >
                      [{el.type}] {el.name}
                    </button>
                    <span className="ml-2 text-[10px] text-[#4A433B] dark:text-neutral-400">
                      z{el.z_index}
                    </span>
                  </div>
                ))}
            </div>
          </PulseCard>
        </div>

        {/* Center Canvas Viewport */}
        <div className="flex flex-col items-center justify-start rounded-lg border border-black/10 bg-[#F4F1EC] p-4 dark:border-white/15 dark:bg-[var(--brand-ink)] lg:col-span-6">
          <canvas
            ref={canvasRef}
            data-testid="creative-visual-canvas"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            className="max-h-[580px] w-full max-w-full cursor-move rounded border border-black/15 bg-white object-contain shadow-sm"
          />
          <p className="mt-2 text-xs text-[#4A433B] dark:text-neutral-400">
            Click any element to select, drag to reposition, or edit exact coordinates and typography on the right.
          </p>
        </div>

        {/* Right Inspector: Canvas & Selected Element Properties */}
        <div className="space-y-4 lg:col-span-3">
          <PulseCard title="Canvas Settings"
        hint={{
          what: "Displays and manages canvas settings controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes canvas settings governance and day-to-day workflow execution.",
        }}
      >
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <label className="font-bold">Background Color</label>
                <input
                  type="color"
                  aria-label="Canvas background color"
                  value={canvasData.background?.color || "#FFFFFF"}
                  onChange={(e) =>
                    commitCanvas({
                      ...canvasData,
                      background: { ...canvasData.background, color: e.target.value },
                    })
                  }
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="font-bold">Width (px)</label>
                  <input
                    type="number"
                    min={64}
                    max={4096}
                    value={canvasData.width}
                    onChange={(e) =>
                      commitCanvas({
                        ...canvasData,
                        width: Math.max(64, Number(e.target.value) || 1080),
                      })
                    }
                    className="mt-1 min-h-9 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                  />
                </div>
                <div>
                  <label className="font-bold">Height (px)</label>
                  <input
                    type="number"
                    min={64}
                    max={4096}
                    value={canvasData.height}
                    onChange={(e) =>
                      commitCanvas({
                        ...canvasData,
                        height: Math.max(64, Number(e.target.value) || 1080),
                      })
                    }
                    className="mt-1 min-h-9 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                  />
                </div>
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Element Inspector"
        hint={{
          what: "Displays and manages element inspector controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes element inspector governance and day-to-day workflow execution.",
        }}
      >
            {!selectedElement ? (
              <p className="text-xs text-[#4A433B] dark:text-neutral-400">
                Select an element on the canvas or layer list.
              </p>
            ) : (
              <div className="space-y-2.5 text-xs">
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => moveLayer(1)}
                    className="rounded border border-black/15 px-2 py-1 font-bold dark:border-white/20"
                  >
                    Bring Forward
                  </button>
                  <button
                    type="button"
                    onClick={() => moveLayer(-1)}
                    className="rounded border border-black/15 px-2 py-1 font-bold dark:border-white/20"
                  >
                    Send Back
                  </button>
                  <button
                    type="button"
                    onClick={deleteSelected}
                    className="rounded bg-[var(--brand-primary)] px-2 py-1 font-bold text-white"
                  >
                    Delete
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <label>
                    X
                    <input
                      type="number"
                      value={selectedElement.x}
                      onChange={(e) => updateSelected({ x: Number(e.target.value) || 0 })}
                      className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                    />
                  </label>
                  <label>
                    Y
                    <input
                      type="number"
                      value={selectedElement.y}
                      onChange={(e) => updateSelected({ y: Number(e.target.value) || 0 })}
                      className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                    />
                  </label>
                  <label>
                    Width
                    <input
                      type="number"
                      min={16}
                      value={selectedElement.width}
                      onChange={(e) =>
                        updateSelected({ width: Math.max(16, Number(e.target.value) || 100) })
                      }
                      className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                    />
                  </label>
                  <label>
                    Height
                    <input
                      type="number"
                      min={16}
                      value={selectedElement.height}
                      onChange={(e) =>
                        updateSelected({ height: Math.max(16, Number(e.target.value) || 40) })
                      }
                      className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                    />
                  </label>
                </div>

                {(selectedElement.type === "text" ||
                  selectedElement.type === "headline" ||
                  selectedElement.type === "cta") && (
                  <>
                    <label className="block">
                      Text Content
                      <textarea
                        rows={2}
                        value={selectedElement.text || ""}
                        onChange={(e) => updateSelected({ text: e.target.value })}
                        className="mt-0.5 w-full rounded border border-black/15 p-1.5 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                      />
                    </label>
                    <label className="block">
                      Font Family
                      <select
                        value={selectedElement.font_family || "Inter, sans-serif"}
                        onChange={(e) => updateSelected({ font_family: e.target.value })}
                        className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                      >
                        {FONT_OPTIONS.map((f) => (
                          <option key={f} value={f}>
                            {f}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      <label>
                        Size
                        <input
                          type="number"
                          min={8}
                          max={200}
                          value={selectedElement.font_size || 24}
                          onChange={(e) =>
                            updateSelected({ font_size: Math.max(8, Number(e.target.value) || 24) })
                          }
                          className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-1.5 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                        />
                      </label>
                      <label>
                        Align
                        <select
                          value={selectedElement.text_align || "left"}
                          onChange={(e) =>
                            updateSelected({
                              text_align: e.target.value as "left" | "center" | "right",
                            })
                          }
                          className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-1 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                        >
                          <option value="left">Left</option>
                          <option value="center">Center</option>
                          <option value="right">Right</option>
                        </select>
                      </label>
                      <label>
                        Color
                        <input
                          type="color"
                          value={selectedElement.color || "#0F172A"}
                          onChange={(e) => updateSelected({ color: e.target.value })}
                          className="mt-0.5 block h-8 w-full"
                        />
                      </label>
                    </div>
                  </>
                )}

                {(selectedElement.type === "shape" || selectedElement.type === "overlay") && (
                  <div className="flex items-center justify-between">
                    <span>Fill Color</span>
                    <input
                      type="color"
                      value={selectedElement.fill_color || "#0F766E"}
                      onChange={(e) => updateSelected({ fill_color: e.target.value })}
                    />
                  </div>
                )}

                {(selectedElement.type === "image" || selectedElement.type === "logo") && (
                  <div className="grid grid-cols-2 gap-2">
                    <label>
                      Crop X
                      <input
                        type="number"
                        min={0}
                        value={selectedElement.crop_x ?? 0}
                        onChange={(e) => updateSelected({ crop_x: Number(e.target.value) || 0 })}
                        className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                      />
                    </label>
                    <label>
                      Crop Y
                      <input
                        type="number"
                        min={0}
                        value={selectedElement.crop_y ?? 0}
                        onChange={(e) => updateSelected({ crop_y: Number(e.target.value) || 0 })}
                        className="mt-0.5 min-h-8 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                      />
                    </label>
                  </div>
                )}

                <label className="block">
                  Opacity ({Math.round((selectedElement.opacity ?? 1) * 100)}%)
                  <input
                    type="range"
                    min={10}
                    max={100}
                    value={Math.round((selectedElement.opacity ?? 1) * 100)}
                    onChange={(e) => updateSelected({ opacity: Number(e.target.value) / 100 })}
                    className="w-full"
                  />
                </label>
              </div>
            )}
          </PulseCard>
        </div>
      </div>

      {/* Bottom Actions: Export, Multi-Platform Adaptation, Save as Template, Versions, Campaign */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <PulseCard title="Export & Publishing"
        hint={{
          what: "Displays and manages export & publishing controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes export & publishing governance and day-to-day workflow execution.",
        }}
      >
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Export format"
              value={exportFormat}
              onChange={(e) =>
                setExportFormat(e.target.value as "PNG" | "JPEG" | "WEBP" | "SVG" | "PDF")
              }
              className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="PNG">PNG (Lossless)</option>
              <option value="JPEG">JPEG (Web)</option>
              <option value="WEBP">WebP (Modern)</option>
              <option value="SVG">SVG (Sanitized Vector)</option>
              <option value="PDF">PDF (Print/Doc)</option>
            </select>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={transparentBg}
                onChange={(e) => setTransparentBg(e.target.checked)}
              />
              Transparent BG
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={stageToPublishing}
                onChange={(e) => setStageToPublishing(e.target.checked)}
              />
              Stage to Calendar Media
            </label>
            <Button
              loading={busy}
              loadingLabel="Exporting"
              onClick={() => void handleExport()}
              icon={<Download />}
              size="sm"
            >
              Export Creative
            </Button>
          </div>
          {lastExport?.signed_download_url && (
            <div className="mt-2 text-xs">
              <a
                href={`/api/v1/creative-studio/exports/${lastExport.id}/download`}
                className="font-bold text-[var(--brand-primary)] underline"
              >
                Download Latest {lastExport.export_format} ({lastExport.file_size_bytes} bytes)
              </a>
            </div>
          )}
        </PulseCard>

        <PulseCard title="Multi-Platform Adaptation & Campaign Link"
        hint={{
          what: "Displays and manages multi-platform adaptation & campaign link controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes multi-platform adaptation & campaign link governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-2 text-xs">
            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Target adaptation format"
                value={adaptFormatKey}
                onChange={(e) => setAdaptFormatKey(e.target.value)}
                className="min-h-10 flex-1 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                {formats.map((f) => (
                  <option key={f.format_key} value={f.format_key}>
                    {f.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleAdaptFormat()}
                className="min-h-10 rounded bg-[var(--brand-ink)] px-3 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Adapt Format
              </button>
            </div>
            {adaptedList.length > 0 && (
              <div className="space-y-1 rounded bg-[#F0FDFA] p-2 dark:bg-[#1E293B]">
                {adaptedList.map((a) => (
                  <div key={a.id} className="flex items-center justify-between gap-2">
                    <span>
                      {a.title} ({a.width}×{a.height})
                    </span>
                    <button
                      type="button"
                      onClick={() => onDocumentUpdated(a)}
                      className="font-bold text-[var(--brand-primary)] underline"
                    >
                      Review in Editor
                    </button>
                  </div>
                ))}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <input
                placeholder="Save as template name..."
                value={templateName}
                onChange={(e) => setTemplateName(e.target.value)}
                className="min-h-9 flex-1 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <button
                type="button"
                disabled={busy || !templateName.trim()}
                onClick={() => void handleSaveAsTemplate()}
                className="min-h-9 rounded border border-black/15 px-3 font-bold dark:border-white/20"
              >
                Save Template
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Attach to campaign"
                value={attachCampaignId}
                onChange={(e) => setAttachCampaignId(e.target.value)}
                className="min-h-9 flex-1 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                <option value="">Attach to Campaign...</option>
                {campaigns.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy || !attachCampaignId}
                onClick={() => void handleAttachCampaign()}
                className="min-h-9 rounded border border-black/15 px-3 font-bold dark:border-white/20"
              >
                Attach
              </button>
              <button
                type="button"
                onClick={() => void handleLoadVersions()}
                className="min-h-9 rounded border border-black/15 px-3 font-bold dark:border-white/20"
              >
                Versions
              </button>
            </div>
            {versions.length > 0 && (
              <div className="max-h-28 space-y-1 overflow-y-auto pt-1">
                {versions.map((v) => (
                  <div key={v.id} className="flex items-center justify-between">
                    <span>
                      v{v.version_number}: {v.change_summary}
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleRestoreVersion(v.version_number)}
                      className="font-bold text-[var(--brand-primary)] underline"
                    >
                      Restore
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
