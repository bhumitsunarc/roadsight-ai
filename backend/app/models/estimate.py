"""Estimate ORM model."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict

if TYPE_CHECKING:
    from app.models.inspection import Inspection
    from app.models.material import Material
    from app.models.measurement import Measurement
    from app.models.pothole import Pothole
    from app.models.user import User


class Estimate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deterministic repair material quantity and cost calculation snapshot."""

    __tablename__ = "estimates"
    __table_args__ = (
        CheckConstraint("volume_m3 > 0", name="estimate_volume_positive"),
        CheckConstraint("mass_kg > 0", name="estimate_mass_positive"),
        CheckConstraint("estimated_cost >= 0", name="estimate_cost_non_negative"),
    )

    inspection_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("inspections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    pothole_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("potholes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    measurement_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("measurements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("materials.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    material_code: Mapped[str] = mapped_column(String(64), nullable=False)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    volume_m3: Mapped[float] = mapped_column(Float, nullable=False)
    compacted_density_kg_m3: Mapped[float] = mapped_column(Float, nullable=False)
    compaction_allowance_pct: Mapped[float] = mapped_column(Float, nullable=False)
    wastage_allowance_pct: Mapped[float] = mapped_column(Float, nullable=False)
    applicable_allowance_factor: Mapped[float] = mapped_column(Float, nullable=False)
    mass_kg: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_kg: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="estimated", nullable=False
    )
    breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSONDict(), nullable=False)
    assumptions_json: Mapped[list[str]] = mapped_column(JSONDict(), nullable=False)

    inspection: Mapped[Inspection | None] = relationship(back_populates="estimates")
    pothole: Mapped[Pothole | None] = relationship(back_populates="estimates")
    measurement: Mapped[Measurement | None] = relationship(back_populates="estimates")
    material: Mapped[Material | None] = relationship(back_populates="estimates")
    created_by: Mapped[User | None] = relationship(back_populates="estimates")
