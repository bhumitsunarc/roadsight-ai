"""Knowledge Document CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.knowledge_document import KnowledgeDocument
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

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
