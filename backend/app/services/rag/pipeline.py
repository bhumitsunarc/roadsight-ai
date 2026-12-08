"""End-to-end RAG ingestion and retrieval pipeline (DB-decoupled)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel

from app.services.ai.gemini import GeminiService
from app.services.rag.chunker import TextChunk, TextChunker
from app.services.rag.embeddings import (
    EmbeddingProvider,
    EmbeddingResult,
    GeminiEmbeddingProvider,
)
from app.services.rag.extractors import DocumentExtractor, ExtractedDocument
from app.services.rag.retriever import (
    PgVectorRetriever,
    RetrievalQuery,
    RetrievalResult,
    RetrievedChunk,
    VectorRetriever,
)


class IngestedDocumentResult(BaseModel):
    """Output of document extraction, deterministic chunking, and optional embedding."""

    document: ExtractedDocument
    chunks: list[TextChunk]
    embeddings: list[EmbeddingResult] = []
    embedding_status: Literal["ready", "unconfigured"]
    message: str


class RAGAnswerResult(BaseModel):
    """Grounded RAG answer contract returning explicit status and honest citations."""

    answer: str
    model: str
    rag_context_used: bool
    rag_status: Literal["ready", "unconfigured"]
    citations: list[RetrievedChunk] = []
    warnings: list[str] = []


class RAGPipeline:
    """Orchestrates extraction, chunking, embedding, pgvector retrieval, and Gemini Q&A."""

    def __init__(
        self,
        *,
        extractor: DocumentExtractor | None = None,
        chunker: TextChunker | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        retriever: VectorRetriever | None = None,
        gemini_service: GeminiService | None = None,
    ) -> None:
        self.extractor = extractor or DocumentExtractor()
        self.chunker = chunker or TextChunker()
        self.embedding_provider = embedding_provider or GeminiEmbeddingProvider()
        self.retriever = retriever or PgVectorRetriever()
        self.gemini_service = gemini_service or GeminiService()

    def status_summary(self) -> dict[str, Any]:
        """Return honest configuration status for `/api/v1/ai/status`."""
        return {
            "status": "architecture_ready",
            "vector_backend": "pgvector_prepared",
            "embeddings_configured": self.embedding_provider.is_configured(),
            "retriever_configured": self.retriever.is_configured(),
        }

    def ingest_document(
        self,
        data: bytes,
        filename: str,
        *,
        metadata: dict[str, Any] | None = None,
        embed: bool = True,
        require_embeddings: bool = False,
    ) -> IngestedDocumentResult:
        """Extract text, deterministically chunk, and optionally compute embeddings."""
        extracted = self.extractor.extract(data, filename, metadata=metadata)
        chunks = self.chunker.chunk(
            extracted.text,
            metadata={
                "source_filename": filename,
                "file_type": extracted.file_type,
                **(metadata or {}),
            },
        )

        if not embed:
            return IngestedDocumentResult(
                document=extracted,
                chunks=chunks,
                embeddings=[],
                embedding_status="unconfigured",
                message="Document extracted and chunked; embedding skipped by caller.",
            )

        if not self.embedding_provider.is_configured():
            if require_embeddings:
                self.embedding_provider.embed_texts([c.content for c in chunks])
            return IngestedDocumentResult(
                document=extracted,
                chunks=chunks,
                embeddings=[],
                embedding_status="unconfigured",
                message=(
                    "Document extracted and chunked deterministically; embeddings not "
                    "generated because GEMINI_API_KEY is unconfigured."
                ),
            )

        embeddings = self.embedding_provider.embed_texts([c.content for c in chunks])
        return IngestedDocumentResult(
            document=extracted,
            chunks=chunks,
            embeddings=embeddings,
            embedding_status="ready",
            message=(
                f"Extracted {len(chunks)} chunk(s) and generated {len(embeddings)} embedding(s)."
            ),
        )

    def retrieve(
        self,
        query_text: str,
        *,
        top_k: int = 5,
        project_id: str | None = None,
        document_type: str | None = None,
        jurisdiction: str | None = None,
    ) -> RetrievalResult:
        """Retrieve matching chunks without fabricating vectors or citations."""
        if not self.embedding_provider.is_configured() or not self.retriever.is_configured():
            return self.retriever.retrieve(
                RetrievalQuery(
                    query_text=query_text,
                    query_embedding=None,
                    top_k=top_k,
                    project_id=project_id,
                    document_type=document_type,
                    jurisdiction=jurisdiction,
                )
            )

        embeddings = self.embedding_provider.embed_texts([query_text])
        query_vector = embeddings[0].values if embeddings else None
        return self.retriever.retrieve(
            RetrievalQuery(
                query_text=query_text,
                query_embedding=query_vector,
                top_k=top_k,
                project_id=project_id,
                document_type=document_type,
                jurisdiction=jurisdiction,
            )
        )

    def retrieve_and_answer(
        self,
        query_text: str,
        *,
        top_k: int = 5,
        project_id: str | None = None,
        document_type: str | None = None,
        jurisdiction: str | None = None,
        system_instruction: str | None = None,
    ) -> RAGAnswerResult:
        """Retrieve grounded context when configured and generate an answer via Gemini."""
        retrieval = self.retrieve(
            query_text,
            top_k=top_k,
            project_id=project_id,
            document_type=document_type,
            jurisdiction=jurisdiction,
        )

        warnings: list[str] = []
        if retrieval.status != "ready":
            warnings.append(
                retrieval.message
                or "RAG vector store/embeddings are unconfigured; answering without retrieved "
                "documents."
            )

        if retrieval.chunks:
            context_blocks = [
                f"[Source: {c.source_filename or c.document_id} | "
                f"chunk {c.chunk_index} | score={c.score:.3f}]\n{c.content}"
                for c in retrieval.chunks
            ]
            augmented_prompt = (
                "Use the following retrieved engineering specification excerpts when relevant:\n\n"
                + "\n\n---\n\n".join(context_blocks)
                + f"\n\nUser Question: {query_text}"
            )
            rag_context_used = True
        else:
            augmented_prompt = query_text
            rag_context_used = False

        llm_result = self.gemini_service.generate_text(
            augmented_prompt,
            system_instruction=system_instruction
            or (
                "You are RoadSight AI's Pavement Specification & Inspection Assistant. "
                "Do not invent citation documents or numeric field measurements."
            ),
        )

        return RAGAnswerResult(
            answer=llm_result.text,
            model=llm_result.model,
            rag_context_used=rag_context_used,
            rag_status=retrieval.status,
            citations=retrieval.chunks if rag_context_used else [],
            warnings=warnings,
        )
