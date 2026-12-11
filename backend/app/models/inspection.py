"""Inspection ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict, SpatialGeometry

if TYPE_CHECKING:
    from app.models.estimate import Estimate
    from app.models.inspection_image import InspectionImage
    from app.models.pothole import Pothole
    from app.models.project import Project
    from app.models.report import Report
    from app.models.road import Road
    from app.models.user import User


class Inspection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Road damage inspection event capturing media, GPS, and field metadata."""

    __tablename__ = "inspections"
    __table_args__ = (
        Index("ix_inspections_status_created_at", "status", "created_at"),
        Index("ix_inspections_project_id_road_id", "project_id", "road_id"),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="longitude_range",
        ),
        CheckConstraint(
            "gps_accuracy_m IS NULL OR gps_accuracy_m >= 0.0",
            name="gps_accuracy_non_negative",
        ),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    road_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("roads.id", ondelete="SET NULL"),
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
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    road_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    inspector_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    capture_source: Mapped[str] = mapped_column(
        String(32), default="manual_upload", nullable=False
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_source: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    gps_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)
    geom: Mapped[Any | None] = mapped_column(
        SpatialGeometry(geometry_type="POINT", srid=4326), nullable=True
    )
    weather_conditions: Mapped[str | None] = mapped_column(String(100), nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONDict(), default=dict, nullable=False
    )

    project: Mapped[Project | None] = relationship(back_populates="inspections")
    road: Mapped[Road | None] = relationship(back_populates="inspections")
    created_by: Mapped[User | None] = relationship(back_populates="inspections")
    images: Mapped[list[InspectionImage]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )
    potholes: Mapped[list[Pothole]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )
    estimates: Mapped[list[Estimate]] = relationship(back_populates="inspection")
    reports: Mapped[list[Report]] = relationship(back_populates="inspection")
