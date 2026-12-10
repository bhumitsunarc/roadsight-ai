"""Material ORM model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.estimate import Estimate
    from app.models.material_price import MaterialPrice


class Material(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reference or custom repair material catalog entry."""

    __tablename__ = "materials"
    __table_args__ = (
        CheckConstraint("compacted_density_kg_m3 > 0", name="density_positive"),
    )

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="asphalt", nullable=False)
    material_type: Mapped[str] = mapped_column(String(64), default="standard", nullable=False)
    compacted_density_kg_m3: Mapped[float] = mapped_column(Float, nullable=False)
    loose_density_kg_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    application_rate_kg_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    default_compaction_allowance_pct: Mapped[float] = mapped_column(
        Float, default=0.0, nullable=False
    )
    default_wastage_allowance_pct: Mapped[float] = mapped_column(
        Float, default=5.0, nullable=False
    )
    unit_of_measure: Mapped[str] = mapped_column(String(16), default="kg", nullable=False)
    specification_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    specifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    prices: Mapped[list[MaterialPrice]] = relationship(
        back_populates="material", cascade="all, delete-orphan"
    )
    estimates: Mapped[list[Estimate]] = relationship(back_populates="material")
