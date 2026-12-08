"""Project ORM model."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID

if TYPE_CHECKING:
    from app.models.inspection import Inspection
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.report import Report
    from app.models.road import Road
    from app.models.user import User


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Road maintenance project or municipal corridor program."""

    __tablename__ = "projects"

    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    jurisdiction: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    owner: Mapped[User | None] = relationship(back_populates="projects")
    roads: Mapped[list[Road]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    inspections: Mapped[list[Inspection]] = relationship(back_populates="project")
    reports: Mapped[list[Report]] = relationship(back_populates="project")
    knowledge_documents: Mapped[list[KnowledgeDocument]] = relationship(back_populates="project")
