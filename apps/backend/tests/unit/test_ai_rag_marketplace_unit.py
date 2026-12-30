"""Unit tests for Phase 2 RAG vector chunking, embeddings, and similarity."""

from __future__ import annotations

from app.modules.ai_engine.rag_marketplace import (
    _chunk_text,
    _compute_embedding,
    _cosine_similarity,
)


def test_chunk_text_splits_long_document_with_overlap() -> None:
    text = " ".join(f"word{i}" for i in range(250))
    chunks = _chunk_text(text, chunk_size=200, overlap=40)
    assert len(chunks) >= 3
    assert all(len(c) <= 200 for c in chunks)


def test_embedding_similarity_ranks_matching_text_higher() -> None:
    q_vec = _compute_embedding("postgresql row level security tenant isolation")
    match_vec = _compute_embedding(
        "PostgreSQL RLS enforces strict tenant isolation per organization"
    )
    unrelated_vec = _compute_embedding("banana smoothie recipe with almond milk")
    assert _cosine_similarity(q_vec, match_vec) > _cosine_similarity(q_vec, unrelated_vec)
