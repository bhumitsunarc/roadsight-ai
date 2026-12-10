"""MaterialPrice ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID

if TYPE_CHECKING:
    from app.models.material import Material
    from app.models.project import Project


class MaterialPrice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unit price schedule for a repair material."""

    __tablename__ = "material_prices"
    __table_args__ = (
        CheckConstraint("price_per_kg >= 0", name="price_non_negative"),
    )

    material_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("materials.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    region: Mapped[str] = mapped_column(String(120), default="global", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    price_per_kg: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    supplier_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    price_source: Mapped[str | None] = mapped_column(String(150), nullable=True)
    is_indicative: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    effective_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    material: Mapped[Material] = relationship(back_populates="prices")
    project: Mapped[Project | None] = relationship()
