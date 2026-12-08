"""RAG ingestion, chunking, embedding, and pgvector retrieval services."""

from app.services.rag.chunker import TextChunk, TextChunker
from app.services.rag.embeddings import (
    EmbeddingNotConfiguredError,
    EmbeddingProvider,
    EmbeddingResult,
    EmbeddingServiceError,
    GeminiEmbeddingProvider,
)
from app.services.rag.extractors import (
    DocumentExtractor,
    ExtractedDocument,
    ExtractorDependencyError,
    UnsupportedDocumentFormatError,
)
from app.services.rag.pipeline import IngestedDocumentResult, RAGAnswerResult, RAGPipeline
from app.services.rag.retriever import (
    PgVectorRetriever,
    RetrievalQuery,
    RetrievalResult,
    RetrievedChunk,
    VectorRetriever,
)

__all__ = [
    "DocumentExtractor",
    "EmbeddingNotConfiguredError",
    "EmbeddingProvider",
    "EmbeddingResult",
    "EmbeddingServiceError",
    "ExtractedDocument",
    "ExtractorDependencyError",
    "GeminiEmbeddingProvider",
    "IngestedDocumentResult",
    "PgVectorRetriever",
    "RAGAnswerResult",
    "RAGPipeline",
    "RetrievalQuery",
    "RetrievalResult",
    "RetrievedChunk",
    "TextChunk",
    "TextChunker",
    "UnsupportedDocumentFormatError",
    "VectorRetriever",
]
