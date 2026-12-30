"""Seed a few published blog posts for the DEV sandbox blog page.

Inserts stable post identity plus one published revision per slug, matching the
shape produced by the admin publish flow. Safe to re-run: existing slugs are
skipped. Not for production use.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path

_p = Path(__file__).resolve().parent.parent
if str(_p) not in sys.path:
    sys.path.insert(0, str(_p))

from app.core.database import AsyncSessionLocal
from app.main import create_application  # noqa: F401  (ensures app wiring + settings load)
from app.modules.cms.blog_models import BlogPost, BlogPostVersion
from sqlalchemy import select

POSTS: list[dict[str, object]] = [
    {
        "slug": "welcome-to-socionai-workspace",
        "title": "Welcome to the SocionAI Workspace",
        "summary": (
            "What the customer workspace covers today: AI-assisted content, omnichannel "
            "publishing, unified inbox, and metered AI usage — all inside one business-isolated home."
        ),
        "paragraphs": [
            (
                "The SocionAI Workspace brings social publishing, Google Business Profile management, "
                "a unified customer inbox, and CRM follow-up into a single dashboard so small teams "
                "can run their marketing without juggling five separate tools."
            ),
            (
                "Every workspace is isolated at the database layer with role-based access control, "
                "and OAuth credentials for connected channels are encrypted at rest with AES-256-GCM."
            ),
            (
                "New accounts start with a 14-day free trial. Connect your channels from Settings, "
                "invite your team, and let the AI Studio draft on-brand posts you can approve before "
                "anything goes live."
            ),
        ],
    },
    {
        "slug": "ai-token-metering-explained",
        "title": "How AI Token Metering Keeps Your Bill Predictable",
        "summary": (
            "Every AI generation reserves estimated usage upfront and settles the exact provider "
            "tokens consumed — with hard monthly caps and zero surprise overages."
        ),
        "paragraphs": [
            (
                "AI features in SocionAI are metered with a two-phase reserve-and-settle flow: an "
                "estimated token cost is reserved before generation, then reconciled against the "
                "provider's exact usage once the response returns."
            ),
            (
                "Your plan includes a hard monthly token allowance. When the cap is reached, "
                "generations pause rather than billing you automatically, so spend stays predictable "
                "for finance teams."
            ),
            (
                "If the primary model is unavailable, requests fail over to the next provider in the "
                "configured chain, and the generated content carries provenance metadata so you always "
                "know how a draft was produced."
            ),
        ],
    },
    {
        "slug": "google-business-profile-tips",
        "title": "Getting More From Your Google Business Profile",
        "summary": (
            "Keep locations accurate, respond to reviews quickly, and publish local updates — "
            "practical habits that improve local search visibility."
        ),
        "paragraphs": [
            (
                "Accurate location data is the foundation of local search performance. Connect your "
                "Google Business Profile locations to the workspace so name, address, phone, and hours "
                "stay consistent across every branch."
            ),
            (
                "Review response speed matters. The unified inbox surfaces new Google reviews alongside "
                "social messages, and sensitive replies — such as responses to reviews under three "
                "stars — can be routed through a team approval gate before publishing."
            ),
            (
                "Publish local updates on a schedule to keep your profile active, and use the built-in "
                "analytics to see which posts drive calls, direction requests, and website visits."
            ),
        ],
    },
]


async def seed_blog_posts() -> dict[str, int]:
    created = 0
    skipped = 0
    async with AsyncSessionLocal() as db:
        now = datetime.now(UTC)
        for post in POSTS:
            slug = post["slug"]
            assert isinstance(slug, str)
            exists = await db.scalar(select(BlogPost.slug).where(BlogPost.slug == slug))
            if exists:
                skipped += 1
                continue
            db.add(BlogPost(slug=slug))
            db.add(
                BlogPostVersion(
                    slug=slug,
                    version=1,
                    title=post["title"],
                    summary=post["summary"],
                    paragraphs=post["paragraphs"],
                    published_at=now,
                )
            )
            created += 1
        await db.commit()
    return {"created": created, "skipped": skipped}


if __name__ == "__main__":
    print(seed_blog_posts.__doc__ or "")
    print(asyncio.run(seed_blog_posts()))
