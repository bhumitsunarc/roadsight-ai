"""Vector retrieval abstractions and parameterized pgvector SQL retriever."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """Retrieved document chunk with similarity score and source metadata."""

    chunk_id: str
    document_id: str
    document_title: str | None = None
    source_filename: str | None = None
    chunk_index: int
    content: str
    score: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = {}


class RetrievalQuery(BaseModel):
    """Normalized query parameters for vector similarity retrieval."""

    query_text: str
    query_embedding: list[float] | None = None
    top_k: int = Field(default=5, ge=1, le=50)
    project_id: str | None = None
    document_type: str | None = None
    jurisdiction: str | None = None


class RetrievalResult(BaseModel):
    """Outcome of a retrieval call, explicitly surfacing configuration state."""

    status: Literal["ready", "unconfigured"]
    vector_backend: str = "pgvector_prepared"
    chunks: list[RetrievedChunk] = []
    message: str = ""
    sql_preview: str | None = None


class VectorRetriever(ABC):
    """Abstract base class for vector similarity retrievers."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the underlying vector index is ready for queries."""

    @abstractmethod
    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        """Retrieve relevant document chunks or report explicit unconfigured status."""


RowExecutor = Callable[[str, dict[str, Any]], Sequence[dict[str, Any]]]


class PgVectorRetriever(VectorRetriever):
    """Parameterized pgvector cosine-distance (<=>) retriever with graceful fallback."""

    def __init__(
        self,
        *,
        db_dialect: str = "none",
        pgvector_available: bool = False,
        executor: RowExecutor | None = None,
    ) -> None:
        self.db_dialect = db_dialect.lower()
        self.pgvector_available = pgvector_available
        self._executor = executor

    def is_configured(self) -> bool:
        return (
            self.db_dialect == "postgresql"
            and self.pgvector_available
            and self._executor is not None
        )

    @staticmethod
    def build_similarity_sql(query: RetrievalQuery) -> tuple[str, dict[str, Any]]:
        """Build a strictly parameterized pgvector cosine-distance SQL query."""
        where_clauses = ["dc.embedding_vector IS NOT NULL"]
        params: dict[str, Any] = {
            "query_vector": query.query_embedding or [],
            "top_k": query.top_k,
        }

        if query.project_id:
            where_clauses.append("kd.project_id = :project_id")
            params["project_id"] = query.project_id
        if query.document_type:
            where_clauses.append("kd.document_type = :document_type")
            params["document_type"] = query.document_type
        if query.jurisdiction:
            where_clauses.append("kd.jurisdiction = :jurisdiction")
            params["jurisdiction"] = query.jurisdiction

        where_sql = " AND ".join(where_clauses)
        sql = (
            "SELECT "
            "dc.id::text AS chunk_id, "
            "dc.document_id::text AS document_id, "
            "kd.title AS document_title, "
            "kd.source_filename AS source_filename, "
            "dc.chunk_index AS chunk_index, "
            "dc.content AS content, "
            "dc.metadata_json AS metadata, "
            "(1.0 - (dc.embedding_vector <=> CAST(:query_vector AS vector))) AS similarity_score "
            "FROM document_chunks dc "
            "JOIN knowledge_documents kd ON kd.id = dc.document_id "
            f"WHERE {where_sql} "
            "ORDER BY dc.embedding_vector <=> CAST(:query_vector AS vector) ASC "
            "LIMIT :top_k"
        )
        return sql, params

    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        """Run similarity search when PostgreSQL + pgvector are ready; else report unconfigured."""
        sql, params = self.build_similarity_sql(query)
        if not self.is_configured():
            reason = (
                "pgvector retrieval is not configured (requires PostgreSQL with pgvector "
                "extension and a query executor)."
            )
            return RetrievalResult(
                status="unconfigured",
                vector_backend="pgvector_prepared",
                chunks=[],
                message=reason,
                sql_preview=sql,
            )

        if not query.query_embedding:
            return RetrievalResult(
                status="unconfigured",
                vector_backend="pgvector_prepared",
                chunks=[],
                message="Query embedding vector is unavailable; cannot run vector search.",
                sql_preview=sql,
            )

        assert self._executor is not None
        rows = self._executor(sql, params)
        chunks = [
            RetrievedChunk(
                chunk_id=str(row["chunk_id"]),
                document_id=str(row["document_id"]),
                document_title=row.get("document_title"),
                source_filename=row.get("source_filename"),
                chunk_index=int(row["chunk_index"]),
                content=str(row["content"]),
                score=max(0.0, min(1.0, float(row.get("similarity_score", 0.0)))),
                metadata=dict(row.get("metadata") or {}),
            )
            for row in rows
        ]
        return RetrievalResult(
            status="ready",
            vector_backend="pgvector_prepared",
            chunks=chunks,
            message=f"Retrieved {len(chunks)} matching chunk(s).",
            sql_preview=sql,
        )
