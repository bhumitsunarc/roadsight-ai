"""Measurement ORM model with provenance, calibration, and verification metadata."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict

if TYPE_CHECKING:
    from app.models.estimate import Estimate
    from app.models.pothole import Pothole


class Measurement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical or estimated dimensional measurement of a pothole with provenance."""

    __tablename__ = "measurements"
    __table_args__ = (
        CheckConstraint("length_m > 0", name="length_positive"),
        CheckConstraint("width_m > 0", name="width_positive"),
        CheckConstraint("depth_m > 0", name="depth_positive"),
        CheckConstraint("volume_m3 > 0", name="volume_positive"),
    )

    pothole_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("potholes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    length_m: Mapped[float] = mapped_column(Float, nullable=False)
    width_m: Mapped[float] = mapped_column(Float, nullable=False)
    depth_m: Mapped[float] = mapped_column(Float, nullable=False)
    surface_area_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_m3: Mapped[float] = mapped_column(Float, nullable=False)
    methodology: Mapped[str] = mapped_column(
        String(64), default="elliptical", nullable=False
    )
    measurement_source: Mapped[str] = mapped_column(
        String(64), default="manual", nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="estimated", nullable=False, index=True
    )
    calibration_status: Mapped[str] = mapped_column(
        String(32), default="uncalibrated", nullable=False
    )
    calibration_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calibration_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reference_object_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_manually_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    pixel_gsd_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    assumptions_json: Mapped[list[Any] | dict[str, Any] | None] = mapped_column(
        JSONDict(), nullable=True
    )
    raw_inputs_json: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)

    pothole: Mapped[Pothole] = relationship(back_populates="measurements")
    estimates: Mapped[list[Estimate]] = relationship(back_populates="measurement")
