"""Report ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict

if TYPE_CHECKING:
    from app.models.inspection import Inspection
    from app.models.project import Project
    from app.models.user import User


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Inspection summary and repair planning report metadata."""

    __tablename__ = "reports"

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    inspection_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("inspections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    report_type: Mapped[str] = mapped_column(
        String(50), default="inspection_summary", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    summary_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    totals_json: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)
    export_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project | None] = relationship(back_populates="reports")
    inspection: Mapped[Inspection | None] = relationship(back_populates="reports")
    created_by: Mapped[User | None] = relationship(back_populates="reports")
