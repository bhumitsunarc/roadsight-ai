"""Pothole ORM model."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict

if TYPE_CHECKING:
    from app.models.estimate import Estimate
    from app.models.inspection import Inspection
    from app.models.inspection_image import InspectionImage
    from app.models.measurement import Measurement
    from app.models.road import Road


class Pothole(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Detected or logged road surface pothole defect."""

    __tablename__ = "potholes"
    __table_args__ = (
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name="confidence_range",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="longitude_range",
        ),
    )

    inspection_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("inspections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    image_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("inspection_images.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    road_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("roads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(64), default="pothole", nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False, index=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    detection_source: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    detection_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_json: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)
    segmentation_polygon_json: Mapped[list[Any] | dict[str, Any] | None] = mapped_column(
        JSONDict(), nullable=True
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)
    repair_status: Mapped[str] = mapped_column(
        String(32), default="open", nullable=False, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    inspection: Mapped[Inspection] = relationship(back_populates="potholes")
    image: Mapped[InspectionImage | None] = relationship(back_populates="potholes")
    road: Mapped[Road | None] = relationship(back_populates="potholes")
    measurements: Mapped[list[Measurement]] = relationship(
        back_populates="pothole", cascade="all, delete-orphan"
    )
    estimates: Mapped[list[Estimate]] = relationship(back_populates="pothole")
