"use client";

import type { AiUsageSummaryDTO } from "@socion/ts-types";
import {
  Camera,
  Coins,
  FileText,
  Globe,
  Hash,
  Image as ImageIcon,
  Mail,
  MapPin,
  Megaphone,
  MessageSquare,
  Search,
  ShoppingBag,
  Sparkles,
  Star,
  Video,
} from "lucide-react";
import React, { useState } from "react";

export type StudioSubTabTarget =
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

interface ContentTypeCardDef {
  id: string;
  label: string;
  desc: string;
  platform: string;
  targetSubTab: StudioSubTabTarget;
  icon: React.ReactNode;
}

const CONTENT_TYPE_CARDS: ContentTypeCardDef[] = [
  {
    id: "BRANDED_POSTER",
    label: "Branded Social Poster",
    desc: "Visual poster with brand logo & SEO tags",
    platform: "Design",
    targetSubTab: "creative_studio",
    icon: <ImageIcon className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "SOCIAL_CAPTION",
    label: "Social Caption",
    desc: "Instagram / Facebook / LinkedIn copy",
    platform: "Social",
    targetSubTab: "social",
    icon: <Camera className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "GOOGLE_POST",
    label: "Google Business Post",
    desc: "GBP update & local offer post",
    platform: "GBP",
    targetSubTab: "social",
    icon: <MapPin className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "REVIEW_REPLY",
    label: "Review Reply",
    desc: "Professional customer review response",
    platform: "Reviews",
    targetSubTab: "social",
    icon: <Star className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "BLOG_ARTICLE",
    label: "Blog Article",
    desc: "Long-form SEO article with headings",
    platform: "Blog",
    targetSubTab: "blog",
    icon: <FileText className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "EMAIL_CAMPAIGN",
    label: "Email Campaign",
    desc: "Marketing email with subject & CTA",
    platform: "Email",
    targetSubTab: "seo",
    icon: <Mail className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "SMS_WHATSAPP",
    label: "SMS / WhatsApp",
    desc: "Short promotional messaging copy",
    platform: "Messaging",
    targetSubTab: "seo",
    icon: <MessageSquare className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "AD_COPY",
    label: "Ad Copy",
    desc: "Google / Meta paid ad copy variants",
    platform: "Ads",
    targetSubTab: "seo",
    icon: <Megaphone className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "LANDING_PAGE",
    label: "Landing Page",
    desc: "Conversion-focused web copy",
    platform: "Web",
    targetSubTab: "blog",
    icon: <Globe className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "PRODUCT_DESC",
    label: "Product Description",
    desc: "Catalogue & e-commerce listing copy",
    platform: "Shop",
    targetSubTab: "seo",
    icon: <ShoppingBag className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "SEO_META",
    label: "SEO Meta Tags",
    desc: "Title, description & keyword tags",
    platform: "SEO",
    targetSubTab: "seo",
    icon: <Search className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
  {
    id: "VIDEO_SCRIPT",
    label: "Video Script",
    desc: "YouTube / Reel script & hooks",
    platform: "Video",
    targetSubTab: "video",
    icon: <Video className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />,
  },
];

export interface AiContentTypeGridProps {
  usage?: AiUsageSummaryDTO;
  onSelectSubTab: (tab: StudioSubTabTarget) => void;
}

export function AiContentTypeGrid({
  usage,
  onSelectSubTab,
}: AiContentTypeGridProps): React.ReactElement {
  const [selectedTypeId, setSelectedTypeId] = useState<string>("SOCIAL_CAPTION");
  const totalGenerations = usage?.total_requests ?? 0;
  const totalTokens = usage?.total_tokens ?? 0;
  const estimatedCost = Number(usage?.verified_cost_usd ?? 0);

  return (
    <div className="space-y-4" data-testid="ai-content-type-grid">
      {/* 3 FinOps KPI Cards */}
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="flex items-center justify-between rounded-[10px] border border-[var(--brand-ink)]/10 bg-white px-4 py-3 dark:border-white/10 dark:bg-[#090D16]">
          <div>
            <p className="text-[11px] font-bold tracking-wider uppercase opacity-65">
              Generations
            </p>
            <p className="mt-0.5 text-xl font-black">{totalGenerations}</p>
          </div>
          <div className="rounded-[8px] bg-[var(--brand-primary)]/10 p-2 text-[var(--brand-primary)]">
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>
        <div className="flex items-center justify-between rounded-[10px] border border-[var(--brand-ink)]/10 bg-white px-4 py-3 dark:border-white/10 dark:bg-[#090D16]">
          <div>
            <p className="text-[11px] font-bold tracking-wider uppercase opacity-65">
              Total Tokens Used
            </p>
            <p className="mt-0.5 text-xl font-black">{totalTokens.toLocaleString()}</p>
          </div>
          <div className="rounded-[8px] bg-[var(--brand-primary)]/10 p-2 text-[var(--brand-primary)]">
            <Hash className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>
        <div className="flex items-center justify-between rounded-[10px] border border-[var(--brand-ink)]/10 bg-white px-4 py-3 dark:border-white/10 dark:bg-[#090D16]">
          <div>
            <p className="text-[11px] font-bold tracking-wider uppercase opacity-65">
              Estimated Cost
            </p>
            <p className="mt-0.5 text-xl font-black">${estimatedCost.toFixed(4)}</p>
          </div>
          <div className="rounded-[8px] bg-[var(--brand-primary)]/10 p-2 text-[var(--brand-primary)]">
            <Coins className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>
      </div>

      {/* 12 Icon-Driven Content Type Cards */}
      <div className="grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
        {CONTENT_TYPE_CARDS.map((card) => {
          const active = selectedTypeId === card.id;
          return (
            <button
              key={card.id}
              type="button"
              data-testid={`ai-type-card-${card.id}`}
              onClick={() => {
                setSelectedTypeId(card.id);
                onSelectSubTab(card.targetSubTab);
              }}
              className={`flex flex-col items-start rounded-[10px] border p-3 text-left transition-colors ${
                active
                  ? "border-[var(--brand-primary)] bg-[#F0FDFA]/70 dark:bg-[#1E293B]"
                  : "border-[var(--brand-ink)]/10 bg-white hover:border-[var(--brand-primary)]/60 dark:border-white/10 dark:bg-[#090D16]"
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span className="rounded-[6px] bg-[var(--brand-primary)]/10 p-1.5">{card.icon}</span>
                <span className="rounded bg-[var(--brand-ink)]/5 px-1.5 py-0.5 text-[10px] font-bold uppercase opacity-70 dark:bg-white/10">
                  {card.platform}
                </span>
              </div>
              <p className="mt-2 text-xs font-extrabold">{card.label}</p>
              <p className="mt-0.5 line-clamp-2 text-[11px] opacity-70">{card.desc}</p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
