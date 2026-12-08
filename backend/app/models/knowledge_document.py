"""KnowledgeDocument ORM model."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict

if TYPE_CHECKING:
    from app.models.document_chunk import DocumentChunk
    from app.models.project import Project
    from app.models.user import User


class KnowledgeDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Engineering specification, SOP, or standard ingested for RAG retrieval."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("chunk_count >= 0", name="chunk_count_non_negative"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(
        String(50), default="specification", nullable=False, index=True
    )
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ingestion_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)

    project: Mapped[Project | None] = relationship(back_populates="knowledge_documents")
    uploaded_by: Mapped[User | None] = relationship(back_populates="knowledge_documents")
    chunks: Mapped[list[DocumentChunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
