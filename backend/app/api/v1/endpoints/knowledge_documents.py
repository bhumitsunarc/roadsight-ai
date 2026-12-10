"""Knowledge Document CRUD and RAG ingestion endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, get_rag_pipeline, get_storage
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.logging import get_logger
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_document import KnowledgeDocument
from app.schemas.common import IDResponse, ListResponse, orm_to_dict
from app.services.rag import RAGPipeline
from app.storage import StorageBackend

logger = get_logger("app.api.v1.knowledge_documents")

router = APIRouter(prefix="/knowledge/documents", tags=["Knowledge Documents"])


class KnowledgeDocumentCreateRequest(BaseModel):
    """Payload to register an engineering specification or SOP document."""

    title: str = Field(..., min_length=1, max_length=255)
    source_filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(default="text/plain", min_length=1, max_length=100)
    storage_key: str = Field(..., min_length=1, max_length=512)
    document_type: str = Field(default="specification", max_length=50)
    jurisdiction: str | None = Field(default=None, max_length=120)
    project_id: uuid.UUID | None = None


class KnowledgeDocumentUploadResponse(BaseModel):
    """Result of uploading and ingesting a repair guideline document into RAG storage."""

    id: str
    title: str
    source_filename: str
    document_type: str
    ingestion_status: str
    chunk_count: int
    embedding_status: str
    message: str


@router.get(
    "",
    response_model=ListResponse,
    summary="List knowledge documents with pagination",
)
def list_knowledge_documents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List knowledge documents with pagination."""
    query = select(KnowledgeDocument)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(KnowledgeDocument.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(k) for k in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new knowledge document record",
)
def create_knowledge_document(
    payload: KnowledgeDocumentCreateRequest,
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new knowledge document record."""
    doc = KnowledgeDocument(
        project_id=payload.project_id,
        title=payload.title,
        document_type=payload.document_type,
        source_filename=payload.source_filename,
        mime_type=payload.mime_type,
        storage_key=payload.storage_key,
        jurisdiction=payload.jurisdiction,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return IDResponse(id=str(doc.id))


@router.post(
    "/upload",
    response_model=KnowledgeDocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a repair guideline or SOP document for RAG",
)
def upload_knowledge_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    document_type: str = Form(default="repair_guideline"),
    jurisdiction: str | None = Form(default=None),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> KnowledgeDocumentUploadResponse:
    """Extract text, chunk, compute embeddings if configured, and save KnowledgeDocument."""
    clean_name = Path(file.filename or "guideline.txt").name
    raw_bytes = file.file.read()
    if not raw_bytes:
        raise BadRequestError("Uploaded guideline document must not be empty.")
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise BadRequestError("Guideline file must not exceed 10 MB.")

    try:
        ingested = rag_pipeline.ingest_document(
            raw_bytes,
            clean_name,
            embed=rag_pipeline.embedding_provider.is_configured(),
            require_embeddings=False,
        )
    except Exception as exc:
        logger.warning("RAG ingestion embedding fallback for '%s': %s", clean_name, exc)
        # Fallback cleanly to deterministic chunking without failing upload if embedding API errors
        ingested = rag_pipeline.ingest_document(
            raw_bytes,
            clean_name,
            embed=False,
            require_embeddings=False,
        )

    doc_id = uuid.uuid4()
    storage_key = f"knowledge/{doc_id}/{clean_name}"
    stored_meta = storage.save_file(
        raw_bytes,
        storage_key,
        mime_type=file.content_type or "text/plain",
    )

    clean_title = (title or "").strip() or Path(clean_name).stem.replace("_", " ").replace("-", " ")
    ingestion_status = "indexed" if ingested.embedding_status == "ready" else "chunked"

    clean_jurisdiction = (
        jurisdiction.strip()[:120] if jurisdiction and jurisdiction.strip() else None
    )

    try:
        doc = KnowledgeDocument(
            id=doc_id,
            title=clean_title[:255],
            document_type=document_type[:50],
            source_filename=clean_name[:255],
            mime_type=(file.content_type or "text/plain")[:100],
            storage_key=stored_meta.storage_key,
            jurisdiction=clean_jurisdiction,
            ingestion_status=ingestion_status,
            chunk_count=len(ingested.chunks),
            metadata_json={"char_count": ingested.document.char_count},
        )
        db.add(doc)
        db.flush()

        for idx, chunk in enumerate(ingested.chunks):
            emb = ingested.embeddings[idx] if idx < len(ingested.embeddings) else None
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_count=chunk.token_estimate,
                    embedding_model=emb.model if emb else None,
                    embedding_dimensions=emb.dimensions if emb else None,
                    embedding_json=emb.values if emb else None,
                    metadata_json=chunk.metadata,
                )
            )
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        storage.delete_file(stored_meta.storage_key)
        raise

    return KnowledgeDocumentUploadResponse(
        id=str(doc.id),
        title=doc.title,
        source_filename=doc.source_filename,
        document_type=doc.document_type,
        ingestion_status=doc.ingestion_status,
        chunk_count=doc.chunk_count,
        embedding_status=ingested.embedding_status,
        message=ingested.message,
    )


@router.delete(
    "/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge document and its RAG chunks",
)
def delete_knowledge_document(
    doc_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
) -> None:
    """Remove a knowledge document and its chunks."""
    doc = db.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise NotFoundError(f"Knowledge document '{doc_id}' was not found.")
    storage_key = doc.storage_key
    db.delete(doc)
    db.commit()
    try:
        storage.delete_file(storage_key)
    except Exception as exc:
        logger.warning("Could not remove stored knowledge file '%s': %s", storage_key, exc)
