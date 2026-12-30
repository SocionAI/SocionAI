"""RAG Vector Engine, Specialized AI Assistant & AI Marketplace Service (Phase 2)."""

from __future__ import annotations

import hashlib
import math
import re
import uuid
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext
from app.modules.ai_engine.models import (
    AiDocument,
    AiDocumentChunk,
    AiKnowledgeBase,
    AiMarketplaceInstallation,
    AiMarketplaceItem,
)

_EMBED_DIM = 64
_DEFAULT_MARKETPLACE_ITEMS: list[dict[str, str]] = [
    {
        "slug": "gbp-review-responder",
        "name": "GBP Review Responder Pro",
        "category": "Reputation",
        "description": "Drafts empathetic, SEO-rich replies for 1–5 star Google Business reviews.",
        "system_prompt": "You are a customer reputation specialist drafting concise, brand-safe GBP review replies.",
        "default_model": "gemini-2.5-flash",
        "icon_name": "Star",
    },
    {
        "slug": "rag-support-concierge",
        "name": "RAG Support Concierge",
        "category": "Support",
        "description": "Answers customer questions grounded strictly in your uploaded knowledge base.",
        "system_prompt": "Answer user questions strictly using retrieved knowledge base citations.",
        "default_model": "gemini-2.5-flash",
        "icon_name": "BookOpen",
    },
    {
        "slug": "b2b-lead-qualifier",
        "name": "B2B Lead Qualifier Agent",
        "category": "CRM & Sales",
        "description": "Scores inbound leads, extracts intent, and drafts tailored outreach follow-ups.",
        "system_prompt": "Qualify inbound leads by budget, authority, need, and timeline.",
        "default_model": "gpt-4o-mini",
        "icon_name": "Briefcase",
    },
    {
        "slug": "omnichannel-campaign-planner",
        "name": "Omnichannel Campaign Planner",
        "category": "Marketing",
        "description": "Builds 14-day multi-platform social, email, and ad calendars from a single brief.",
        "system_prompt": "Create cohesive multi-channel marketing campaign calendars with clear CTAs.",
        "default_model": "claude-3-5-sonnet",
        "icon_name": "Megaphone",
    },
]

_FAQ_ENTRIES: list[dict[str, str]] = [
    {
        "q": "How does tenant data isolation work?",
        "a": "Every tenant-scoped table enforces PostgreSQL Row-Level Security (RLS) keyed to organization_id.",
        "category": "Security",
    },
    {
        "q": "How are OAuth tokens stored?",
        "a": "All social and ad OAuth tokens are encrypted with AES-256-GCM using a unique 12-byte IV per record.",
        "category": "Security",
    },
    {
        "q": "How is AI usage metered?",
        "a": "AI requests use two-phase Redis reserve and PostgreSQL settlement based on exact token usage.",
        "category": "Billing",
    },
    {
        "q": "How do agencies manage multiple client workspaces?",
        "a": "Agency accounts use the Organization Switcher in the SocionAI Workspace header to switch client contexts.",
        "category": "Workspaces",
    },
]


def _compute_embedding(text: str) -> list[float]:
    """Deterministic 64-dim hashed token embedding normalized to unit length."""
    vec = [0.0] * _EMBED_DIM
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % _EMBED_DIM
        sign = 1.0 if (digest[2] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return float(sum(x * y for x, y in zip(a, b, strict=True)))


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 60) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


async def list_knowledge_bases(db: AsyncSession, ctx: TenantContext) -> list[dict[str, Any]]:
    rows = (
        (
            await db.execute(
                select(AiKnowledgeBase)
                .where(AiKnowledgeBase.organization_id == ctx.organization.id)
                .order_by(desc(AiKnowledgeBase.created_at))
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "description": r.description,
            "embedding_model": r.embedding_model,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


async def create_knowledge_base(
    db: AsyncSession, ctx: TenantContext, *, name: str, description: str = ""
) -> dict[str, Any]:
    kb = AiKnowledgeBase(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        name=name.strip(),
        description=description.strip(),
    )
    db.add(kb)
    await db.commit()
    await db.refresh(kb)
    return {
        "id": str(kb.id),
        "name": kb.name,
        "description": kb.description,
        "embedding_model": kb.embedding_model,
        "status": kb.status,
        "created_at": kb.created_at.isoformat(),
    }


async def list_documents(
    db: AsyncSession, ctx: TenantContext, *, kb_id: uuid.UUID
) -> list[dict[str, Any]]:
    rows = (
        (
            await db.execute(
                select(AiDocument)
                .where(
                    AiDocument.organization_id == ctx.organization.id,
                    AiDocument.knowledge_base_id == kb_id,
                )
                .order_by(desc(AiDocument.created_at))
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "knowledge_base_id": str(r.knowledge_base_id),
            "title": r.title,
            "source_type": r.source_type,
            "chunk_count": r.chunk_count,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


async def ingest_document(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    kb_id: uuid.UUID,
    title: str,
    content_text: str,
    source_type: str = "TEXT",
) -> dict[str, Any]:
    kb = (
        await db.execute(
            select(AiKnowledgeBase).where(
                AiKnowledgeBase.id == kb_id,
                AiKnowledgeBase.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if kb is None:
        raise ResourceNotFoundException("Knowledge base not found.")

    chunks = _chunk_text(content_text)
    doc = AiDocument(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        knowledge_base_id=kb.id,
        title=title.strip(),
        source_type=source_type,
        content_text=content_text,
        chunk_count=len(chunks),
        status="INDEXED",
    )
    db.add(doc)
    await db.flush()

    for idx, chunk in enumerate(chunks):
        db.add(
            AiDocumentChunk(
                organization_id=ctx.organization.id,
                tenant_id=ctx.organization.id,
                knowledge_base_id=kb.id,
                document_id=doc.id,
                chunk_index=idx,
                content_text=chunk,
                embedding_json=_compute_embedding(chunk),
                token_count=max(1, len(chunk.split())),
            )
        )
    await db.commit()
    await db.refresh(doc)
    return {
        "id": str(doc.id),
        "knowledge_base_id": str(doc.knowledge_base_id),
        "title": doc.title,
        "chunk_count": doc.chunk_count,
        "status": doc.status,
        "created_at": doc.created_at.isoformat(),
    }


async def query_knowledge_base(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    kb_id: uuid.UUID,
    query: str,
    top_k: int = 4,
) -> dict[str, Any]:
    chunks = (
        (
            await db.execute(
                select(AiDocumentChunk).where(
                    AiDocumentChunk.organization_id == ctx.organization.id,
                    AiDocumentChunk.knowledge_base_id == kb_id,
                )
            )
        )
        .scalars()
        .all()
    )
    q_vec = _compute_embedding(query)
    scored = [
        (
            _cosine_similarity(q_vec, c.embedding_json or []),
            c,
        )
        for c in chunks
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    top = scored[:top_k]
    matches = [
        {
            "chunk_id": str(c.id),
            "document_id": str(c.document_id),
            "score": round(score, 4),
            "excerpt": c.content_text,
        }
        for score, c in top
        if score > 0
    ]
    answer = (
        " ".join(m["excerpt"] for m in matches[:2])
        if matches
        else "No matching passages found in the selected knowledge base."
    )
    return {"query": query, "matches": matches, "answer": answer}


async def run_specialized_assistant(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    mode: str,
    message: str,
    kb_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    citations: list[dict[str, Any]] = []
    if kb_id is not None:
        rag = await query_knowledge_base(db, ctx, kb_id=kb_id, query=message, top_k=3)
        citations = rag["matches"]

    if mode == "faq":
        q_lower = message.lower()
        hits = [
            f
            for f in _FAQ_ENTRIES
            if any(w in f["q"].lower() or w in f["a"].lower() for w in q_lower.split())
        ]
        reply = (
            "\n\n".join(f"**{h['q']}**\n{h['a']}" for h in hits[:2])
            if hits
            else "Here are our top platform FAQs: " + "; ".join(f["q"] for f in _FAQ_ENTRIES)
        )
    elif citations:
        reply = f"[{mode.upper()} ASSISTANT] Based on your Knowledge Base:\n\n" + "\n\n".join(
            f"• {c['excerpt']}" for c in citations
        )
    else:
        reply = (
            f"[{mode.upper()} ASSISTANT] Ready to assist with '{message}'. "
            "Select a Knowledge Base to ground responses in your uploaded documents."
        )

    return {"mode": mode, "reply": reply, "citations": citations, "faqs": _FAQ_ENTRIES}


async def ensure_marketplace_seeded(db: AsyncSession) -> None:
    existing = (await db.execute(select(AiMarketplaceItem.slug))).scalars().all()
    existing_slugs = set(existing)
    added = False
    for spec in _DEFAULT_MARKETPLACE_ITEMS:
        if spec["slug"] not in existing_slugs:
            db.add(AiMarketplaceItem(**spec))
            added = True
    if added:
        await db.commit()


async def list_marketplace(db: AsyncSession, ctx: TenantContext) -> list[dict[str, Any]]:
    await ensure_marketplace_seeded(db)
    items = (
        (await db.execute(select(AiMarketplaceItem).where(AiMarketplaceItem.is_active.is_(True))))
        .scalars()
        .all()
    )
    installed_ids = set(
        (
            await db.execute(
                select(AiMarketplaceInstallation.item_id).where(
                    AiMarketplaceInstallation.organization_id == ctx.organization.id
                )
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(item.id),
            "slug": item.slug,
            "name": item.name,
            "category": item.category,
            "description": item.description,
            "default_model": item.default_model,
            "icon_name": item.icon_name,
            "installed": item.id in installed_ids,
        }
        for item in items
    ]


async def install_marketplace_item(
    db: AsyncSession, ctx: TenantContext, *, item_id: uuid.UUID
) -> dict[str, Any]:
    item = (
        await db.execute(select(AiMarketplaceItem).where(AiMarketplaceItem.id == item_id))
    ).scalar_one_or_none()
    if item is None:
        raise ResourceNotFoundException("Marketplace item not found.")

    existing = (
        await db.execute(
            select(AiMarketplaceInstallation).where(
                AiMarketplaceInstallation.organization_id == ctx.organization.id,
                AiMarketplaceInstallation.item_id == item_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = AiMarketplaceInstallation(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            item_id=item_id,
            installed_by_user_id=ctx.user.id,
        )
        db.add(existing)
        await db.commit()
    return {"item_id": str(item_id), "installed": True}


async def uninstall_marketplace_item(
    db: AsyncSession, ctx: TenantContext, *, item_id: uuid.UUID
) -> dict[str, Any]:
    existing = (
        await db.execute(
            select(AiMarketplaceInstallation).where(
                AiMarketplaceInstallation.organization_id == ctx.organization.id,
                AiMarketplaceInstallation.item_id == item_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        await db.delete(existing)
        await db.commit()
    return {"item_id": str(item_id), "installed": False}
