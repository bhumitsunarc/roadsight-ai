"""Knowledge Document CRUD endpoints with vector search support."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_document import KnowledgeDocument
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/knowledge/documents", tags=["Knowledge Documents"])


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
    total = db.scalar(
        select(func.count(KnowledgeDocument.id))
        .select_from(KnowledgeDocument)
    ) or 0
    rows = db.scalars(
        query.order_by(KnowledgeDocument.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [k.model_dump() for k in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new knowledge document record",
)
def create_knowledge_document(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new knowledge document record."""
    doc = KnowledgeDocument(title="New Knowledge Document")
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return IDResponse(id=str(doc.id))