"""Database-backed RAG retrieval over stored DocumentChunk and KnowledgeDocument rows."""

from __future__ import annotations

import math
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.logging import get_logger
from app.models.document_chunk import DocumentChunk
from app.schemas.inspection import RagCitationSummary
from app.services.rag import RAGPipeline

logger = get_logger("app.services.rag.knowledge_retrieval")

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    score = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, float(score)))


def _lexical_overlap_score(query_tokens: set[str], content: str) -> float:
    if not query_tokens:
        return 0.0
    doc_tokens = set(_TOKEN_RE.findall(content.lower()))
    if not doc_tokens:
        return 0.0
    overlap = len(query_tokens & doc_tokens)
    if overlap == 0:
        return 0.0
    return min(1.0, overlap / max(1.0, math.sqrt(len(query_tokens) * len(doc_tokens))))


def retrieve_relevant_knowledge(
    db: Session,
    query_text: str,
    rag_pipeline: RAGPipeline,
    *,
    top_k: int = 4,
) -> list[RagCitationSummary]:
    """Retrieve stored knowledge document chunks using vector cosine or lexical matching."""
    chunks = db.scalars(
        select(DocumentChunk)
        .options(selectinload(DocumentChunk.document))
        .order_by(DocumentChunk.created_at.desc())
        .limit(250)
    ).all()

    if not chunks:
        return []

    query_embedding: list[float] | None = None
    has_vectors = any(isinstance(c.embedding_json, list) and c.embedding_json for c in chunks)
    if has_vectors and rag_pipeline.embedding_provider.is_configured():
        try:
            embedded = rag_pipeline.embedding_provider.embed_texts([query_text])
            if embedded:
                query_embedding = embedded[0].values
        except Exception as exc:
            logger.warning("RAG query embedding fell back to lexical matching: %s", exc)

    query_tokens = set(_TOKEN_RE.findall(query_text.lower()))
    scored: list[tuple[float, DocumentChunk]] = []

    for chunk in chunks:
        score = 0.0
        if (
            query_embedding is not None
            and isinstance(chunk.embedding_json, list)
            and len(chunk.embedding_json) == len(query_embedding)
        ):
            score = _cosine_similarity(query_embedding, chunk.embedding_json)
        else:
            score = _lexical_overlap_score(query_tokens, chunk.content)
            # Small baseline score if user uploaded repair docs and query is broad
            if score == 0.0:
                score = 0.25

        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[RagCitationSummary] = []
    for score, chunk in scored[:top_k]:
        doc: Any = chunk.document
        results.append(
            RagCitationSummary(
                document_id=str(chunk.document_id),
                document_title=doc.title if doc else "Repair Guideline",
                source_filename=doc.source_filename if doc else "guideline.txt",
                content=chunk.content,
                score=round(float(score), 4),
            )
        )
    return results
