"use client";

import type {
  BrandAssetCollectionDTO,
  BrandAssetDTO,
  BrandAssetVersionDTO,
  BrandGuidelineDTO,
  Business,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { FolderPlus, Save, Upload } from "lucide-react";
import React, { useState } from "react";

interface BrandAssetsAndGuidelinesViewProps {
  accessToken: string | null;
  activeOrgId: string | null;
  mode: "assets" | "guidelines";
  businesses: Business[];
  guidelines: BrandGuidelineDTO[];
  collections: BrandAssetCollectionDTO[];
  brandAssets: BrandAssetDTO[];
  unusedAssets: BrandAssetDTO[];
  onRefreshStudio: () => Promise<void>;
}

const ASSET_CATEGORIES = [
  "PRIMARY_LOGO",
  "SECONDARY_LOGO",
  "LIGHT_LOGO",
  "DARK_LOGO",
  "BRAND_ICON",
  "BRAND_ILLUSTRATION",
  "PRODUCT_IMAGE",
  "SERVICE_IMAGE",
  "BACKGROUND_IMAGE",
  "FONT",
  "BRAND_PATTERN",
  "MARKETING_BANNER",
  "APPROVED_TEMPLATE",
  "OTHER",
];

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Failed to read file."));
    reader.readAsDataURL(file);
  });
}

export function BrandAssetsAndGuidelinesView({
  accessToken,
  activeOrgId,
  mode,
  businesses,
  guidelines,
  collections,
  brandAssets,
  unusedAssets,
  onRefreshStudio,
}: BrandAssetsAndGuidelinesViewProps): React.ReactElement {
  const authOpts = { accessToken, organizationId: activeOrgId };
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Asset Filters & Upload State
  const [bizId, setBizId] = useState<string>(businesses[0]?.id ?? "");
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [collFilter, setCollFilter] = useState("");
  const [showUnusedOnly, setShowUnusedOnly] = useState(false);

  const [assetName, setAssetName] = useState("");
  const [assetCategory, setAssetCategory] = useState("PRIMARY_LOGO");
  const [assetCollectionId, setAssetCollectionId] = useState("");
  const [assetTags, setAssetTags] = useState("brand, primary");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [newCollectionName, setNewCollectionName] = useState("");
  const [versionsAssetId, setVersionsAssetId] = useState<string | null>(null);
  const [assetVersions, setAssetVersions] = useState<BrandAssetVersionDTO[]>([]);

  // Brand Guideline Form State
  const [gBrandName, setGBrandName] = useState("");
  const [gVoice, setGVoice] = useState("Authoritative yet approachable");
  const [gTone, setGTone] = useState("Clear, confident, customer-centric");
  const [gVisualStyle, setGVisualStyle] = useState("Clean editorial photography");
  const [gPrimaryColor, setGPrimaryColor] = useState("#1E293B");
  const [gSecondaryColor, setGSecondaryColor] = useState("#0F766E");
  const [gAccentColor, setGAccentColor] = useState("#D97706");
  const [gHeadingFont, setGHeadingFont] = useState("Inter");
  const [gBodyFont, setGBodyFont] = useState("Roboto");
  const [gLogoRule, setGLogoRule] = useState("Top-right safe zone with 24px clear space");
  const [gMessaging, setGMessaging] = useState("Quality craftsmanship, Transparent pricing");
  const [gRestrictions, setGRestrictions] = useState("No unverified discounts, Avoid neon gradients");
  const [gIsDefault, setGIsDefault] = useState(true);

  const activeBizId = bizId || businesses[0]?.id || "";

  const handleUploadAsset = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeBizId || !selectedFile || !assetName.trim()) return;
    setBusy(true);
    setNotice(null);
    setErrorMsg(null);
    try {
      const b64 = await fileToBase64(selectedFile);
      const res = await apiRequest<BrandAssetDTO>("/api/v1/creative-studio/brand-assets", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: activeBizId,
          collection_id: assetCollectionId || null,
          name: assetName.trim(),
          category: assetCategory,
          filename: selectedFile.name,
          declared_mime_type: selectedFile.type || null,
          content_base64: b64,
          tags: assetTags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        },
      });
      const warnings = (res.meta?.warnings as string[] | undefined) ?? [];
      setNotice(
        `Uploaded '${res.data.name}' (${res.data.mime_type}, ${res.data.file_size_bytes} bytes).` +
          (warnings.length ? ` Notes: ${warnings.join(" ")}` : "")
      );
      setAssetName("");
      setSelectedFile(null);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to upload brand asset.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateCollection = async (): Promise<void> => {
    if (!activeBizId || !newCollectionName.trim()) return;
    setBusy(true);
    try {
      await apiRequest("/api/v1/creative-studio/brand-collections", {
        method: "POST",
        ...authOpts,
        body: { business_id: activeBizId, name: newCollectionName.trim() },
      });
      setNewCollectionName("");
      setNotice("Created brand asset collection.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create collection.");
    } finally {
      setBusy(false);
    }
  };

  const handleArchiveToggle = async (asset: BrandAssetDTO): Promise<void> => {
    setBusy(true);
    try {
      const action = asset.is_archived ? "restore" : "archive";
      await apiRequest(`/api/v1/creative-studio/brand-assets/${asset.id}/${action}`, {
        method: "POST",
        ...authOpts,
      });
      setNotice(`Asset '${asset.name}' ${asset.is_archived ? "restored" : "archived"}.`);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update asset state.");
    } finally {
      setBusy(false);
    }
  };

  const handleLoadVersions = async (assetId: string): Promise<void> => {
    setVersionsAssetId(assetId);
    try {
      const res = await apiRequest<BrandAssetVersionDTO[]>(
        `/api/v1/creative-studio/brand-assets/${assetId}/versions`,
        authOpts
      );
      setAssetVersions(res.data);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to load versions.");
    }
  };

  const handleCreateGuideline = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeBizId || !gBrandName.trim()) return;
    setBusy(true);
    setNotice(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/creative-studio/brand-guidelines", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: activeBizId,
          brand_name: gBrandName.trim(),
          is_default: gIsDefault,
          color_palette_json: {
            primary_color: gPrimaryColor,
            secondary_color: gSecondaryColor,
            accent_color: gAccentColor,
            surface_color: "#FFFFFF",
          },
          typography_json: {
            heading_font: gHeadingFont,
            body_font: gBodyFont,
          },
          brand_voice: gVoice,
          tone_of_communication: gTone,
          visual_style: gVisualStyle,
          logo_placement_rules_json: { rule: gLogoRule },
          spacing_guidance_json: { safe_margin_pct: 8 },
          background_preferences_json: { preferred: ["clean_light", "brand_neutral"] },
          approved_messaging_json: gMessaging
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          brand_restrictions_json: gRestrictions
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        },
      });
      setGBrandName("");
      setNotice("Saved customer brand guideline kit (kept strictly separate from SocionAI branding).");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save brand kit.");
    } finally {
      setBusy(false);
    }
  };

  const displayedAssets = (showUnusedOnly ? unusedAssets : brandAssets).filter((a) => {
    if (catFilter && a.category !== catFilter) return false;
    if (collFilter && a.collection_id !== collFilter) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        a.name.toLowerCase().includes(q) ||
        a.category.toLowerCase().includes(q) ||
        (a.tags_json || []).some((t) => t.toLowerCase().includes(q))
      );
    }
    return true;
  });

  if (mode === "guidelines") {
    return (
      <div className="space-y-4">
        {notice && (
          <div className="rounded bg-emerald-50 p-3 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            {notice}
          </div>
        )}
        {errorMsg && (
          <div className="rounded bg-red-50 p-3 text-xs font-medium text-red-900 dark:bg-red-950/40 dark:text-red-200">
            {errorMsg}
          </div>
        )}

        <PulseCard title="Create Customer Brand Guideline Profile"
        hint={{
          what: "Displays and manages create customer brand guideline profile controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create customer brand guideline profile governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleCreateGuideline(e)} className="grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
            <label className="block">
              <span className="font-bold">Business</span>
              <select
                value={activeBizId}
                onChange={(e) => setBizId(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                {businesses.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="font-bold">Brand Kit Name</span>
              <input
                required
                value={gBrandName}
                onChange={(e) => setGBrandName(e.target.value)}
                placeholder="e.g. Seasonal Retail Brand Kit"
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Visual Style</span>
              <input
                value={gVisualStyle}
                onChange={(e) => setGVisualStyle(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <div className="flex items-center gap-3">
              <label className="font-bold">
                Primary
                <input
                  type="color"
                  value={gPrimaryColor}
                  onChange={(e) => setGPrimaryColor(e.target.value)}
                  className="ml-1.5 align-middle"
                />
              </label>
              <label className="font-bold">
                Secondary
                <input
                  type="color"
                  value={gSecondaryColor}
                  onChange={(e) => setGSecondaryColor(e.target.value)}
                  className="ml-1.5 align-middle"
                />
              </label>
              <label className="font-bold">
                Accent
                <input
                  type="color"
                  value={gAccentColor}
                  onChange={(e) => setGAccentColor(e.target.value)}
                  className="ml-1.5 align-middle"
                />
              </label>
            </div>
            <label className="block">
              <span className="font-bold">Heading / Body Fonts</span>
              <div className="mt-1 flex gap-2">
                <input
                  value={gHeadingFont}
                  onChange={(e) => setGHeadingFont(e.target.value)}
                  className="min-h-10 w-1/2 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                />
                <input
                  value={gBodyFont}
                  onChange={(e) => setGBodyFont(e.target.value)}
                  className="min-h-10 w-1/2 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                />
              </div>
            </label>
            <label className="block">
              <span className="font-bold">Logo Placement Rule</span>
              <input
                value={gLogoRule}
                onChange={(e) => setGLogoRule(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Brand Voice & Tone</span>
              <input
                value={`${gVoice} — ${gTone}`}
                onChange={(e) => {
                  setGVoice(e.target.value);
                  setGTone(e.target.value);
                }}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Approved Messaging (comma-separated)</span>
              <input
                value={gMessaging}
                onChange={(e) => setGMessaging(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Brand Restrictions (comma-separated)</span>
              <input
                value={gRestrictions}
                onChange={(e) => setGRestrictions(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <div className="flex items-center justify-between md:col-span-3">
              <label className="flex items-center gap-2 font-bold">
                <input
                  type="checkbox"
                  checked={gIsDefault}
                  onChange={(e) => setGIsDefault(e.target.checked)}
                />
                Set as Default Brand Kit for Business
              </label>
              <Button
                type="submit"
                disabled={!activeBizId}
                loading={busy}
                loadingLabel="Saving"
                icon={<Save />}
              >
                Save Brand Kit
              </Button>
            </div>
          </form>
        </PulseCard>

        <PulseCard title={`Customer Brand Guideline Kits (${guidelines.length})`}>
          {guidelines.length === 0 ? (
            <p className="text-xs text-[#4A433B] dark:text-neutral-400">
              No custom brand kits created yet. Add one above to enforce logos, palettes, and restrictions across AI creatives.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {guidelines.map((g) => (
                <div
                  key={g.id}
                  className="rounded border border-black/15 p-3 text-xs dark:border-white/20"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-bold">{g.brand_name}</span>
                    {g.is_default && <StatusBadge status="ACTIVE" />}
                  </div>
                  <p className="mt-1 text-[#4A433B] dark:text-neutral-300">
                    Style: {g.visual_style || "Custom"} · Voice: {g.brand_voice || "Default"}
                  </p>
                  <p className="mt-1">
                    Restrictions: {(g.brand_restrictions_json || []).join(", ") || "None"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {notice && (
        <div className="rounded bg-emerald-50 p-3 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {notice}
        </div>
      )}
      {errorMsg && (
        <div className="rounded bg-red-50 p-3 text-xs font-medium text-red-900 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      <PulseCard title="Upload Brand Asset (Private Signed Storage + Validation)"
        hint={{
          what: "Displays and manages upload brand asset (private signed storage + validation) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes upload brand asset (private signed storage + validation) governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleUploadAsset(e)} className="grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
          <label className="block">
            <span className="font-bold">Business</span>
            <select
              value={activeBizId}
              onChange={(e) => setBizId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Asset Name</span>
            <input
              required
              value={assetName}
              onChange={(e) => setAssetName(e.target.value)}
              placeholder="e.g. Primary Dark Logo"
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">Category</span>
            <select
              value={assetCategory}
              onChange={(e) => setAssetCategory(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {ASSET_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Collection / Folder</span>
            <select
              value={assetCollectionId}
              onChange={(e) => setAssetCollectionId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">Unassigned</option>
              {collections.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Tags (comma-separated)</span>
            <input
              value={assetTags}
              onChange={(e) => setAssetTags(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">File (PNG, JPEG, WebP, SVG, Font)</span>
            <input
              type="file"
              required
              accept="image/*,.svg,.woff2,.ttf,.otf,.pdf"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="mt-1 block w-full text-xs"
            />
          </label>
          <div className="flex flex-wrap items-center justify-between gap-2 md:col-span-3">
            <div className="flex items-center gap-2">
              <input
                placeholder="New folder name..."
                value={newCollectionName}
                onChange={(e) => setNewCollectionName(e.target.value)}
                className="min-h-9 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <Button
                disabled={!newCollectionName.trim()}
                loading={busy}
                loadingLabel="Creating"
                onClick={() => void handleCreateCollection()}
                icon={<FolderPlus />}
                variant="outline"
                size="sm"
              >
                + Folder
              </Button>
            </div>
            <Button
              type="submit"
              disabled={!selectedFile || !assetName.trim()}
              loading={busy}
              loadingLabel="Uploading"
              icon={<Upload />}
            >
              Upload Brand Asset
            </Button>
          </div>
        </form>
      </PulseCard>

      <PulseCard title={`Centralized Brand Asset Library (${displayedAssets.length})`}>
        <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
          <input
            aria-label="Search brand assets"
            placeholder="Search name or tag..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="min-h-10 rounded border border-black/15 px-3 dark:border-white/20 dark:bg-[var(--brand-ink)]"
          />
          <select
            aria-label="Filter asset category"
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
          >
            <option value="">All Categories</option>
            {ASSET_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c.replaceAll("_", " ")}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter asset collection"
            value={collFilter}
            onChange={(e) => setCollFilter(e.target.value)}
            className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
          >
            <option value="">All Folders</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 font-bold">
            <input
              type="checkbox"
              checked={showUnusedOnly}
              onChange={(e) => setShowUnusedOnly(e.target.checked)}
            />
            Unused Assets Only ({unusedAssets.length})
          </label>
        </div>

        {displayedAssets.length === 0 ? (
          <p className="text-xs text-[#4A433B] dark:text-neutral-400">
            No matching brand assets found.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {displayedAssets.map((a) => (
              <div
                key={a.id}
                className="flex flex-col justify-between rounded border border-black/15 p-3 text-xs dark:border-white/20"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-bold">{a.name}</span>
                    <StatusBadge status={a.approval_status} />
                  </div>
                  <p className="mt-1 text-[11px] text-[#4A433B] dark:text-neutral-400">
                    {a.category} · {a.file_type.toUpperCase()} ·{" "}
                    {a.width && a.height ? `${a.width}×${a.height}` : "N/A"} · v
                    {a.current_version_number}
                  </p>
                  <p className="text-[11px] text-[#4A433B] dark:text-neutral-400">
                    Used in {a.usage_count} creative(s) · Scan: {a.virus_scan_status}
                  </p>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <a
                    href={`/api/v1/creative-studio/brand-assets/${a.id}/download`}
                    className="rounded border border-black/15 px-2 py-1 font-bold dark:border-white/20"
                  >
                    Download
                  </a>
                  <button
                    type="button"
                    onClick={() => void handleLoadVersions(a.id)}
                    className="rounded border border-black/15 px-2 py-1 font-bold dark:border-white/20"
                  >
                    Versions
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleArchiveToggle(a)}
                    className="rounded border border-black/15 px-2 py-1 font-bold dark:border-white/20"
                  >
                    {a.is_archived ? "Restore" : "Archive"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {versionsAssetId && assetVersions.length > 0 && (
          <div className="mt-4 rounded border border-black/15 bg-[#F0FDFA] p-3 text-xs dark:border-white/20 dark:bg-[#1E293B]">
            <div className="flex items-center justify-between font-bold">
              <span>Asset Version History</span>
              <button type="button" onClick={() => setVersionsAssetId(null)} className="underline">
                Close
              </button>
            </div>
            <ul className="mt-2 space-y-1">
              {assetVersions.map((v) => (
                <li key={v.id}>
                  v{v.version_number} · {v.mime_type} ({v.file_size_bytes} bytes) —{" "}
                  {v.change_notes || "Uploaded"}
                </li>
              ))}
            </ul>
          </div>
        )}
      </PulseCard>
    </div>
  );
}
