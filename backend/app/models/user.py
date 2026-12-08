"""User ORM model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.estimate import Estimate
    from app.models.inspection import Inspection
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.project import Project
    from app.models.report import Report


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Platform user synchronized with Clerk or local operator profiles."""

    __tablename__ = "users"

    clerk_user_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="engineer", nullable=False)
    organization: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    projects: Mapped[list[Project]] = relationship(back_populates="owner")
    inspections: Mapped[list[Inspection]] = relationship(back_populates="created_by")
    estimates: Mapped[list[Estimate]] = relationship(back_populates="created_by")
    reports: Mapped[list[Report]] = relationship(back_populates="created_by")
    knowledge_documents: Mapped[list[KnowledgeDocument]] = relationship(
        back_populates="uploaded_by"
    )
