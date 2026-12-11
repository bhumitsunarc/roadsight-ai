"""Road ORM model."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict, SpatialGeometry

if TYPE_CHECKING:
    from app.models.inspection import Inspection
    from app.models.pothole import Pothole
    from app.models.project import Project


class Road(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Monitored road corridor or segment."""

    __tablename__ = "roads"
    __table_args__ = (
        CheckConstraint(
            "start_lat IS NULL OR (start_lat >= -90.0 AND start_lat <= 90.0)",
            name="start_lat_range",
        ),
        CheckConstraint(
            "start_lng IS NULL OR (start_lng >= -180.0 AND start_lng <= 180.0)",
            name="start_lng_range",
        ),
        CheckConstraint(
            "end_lat IS NULL OR (end_lat >= -90.0 AND end_lat <= 90.0)",
            name="end_lat_range",
        ),
        CheckConstraint(
            "end_lng IS NULL OR (end_lng >= -180.0 AND end_lng <= 180.0)",
            name="end_lng_range",
        ),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    road_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    surface_type: Mapped[str] = mapped_column(String(64), default="asphalt", nullable=False)
    length_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    lanes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    route_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)
    route_geom: Mapped[Any | None] = mapped_column(
        SpatialGeometry(geometry_type="LINESTRING", srid=4326), nullable=True
    )

    project: Mapped[Project | None] = relationship(back_populates="roads")
    inspections: Mapped[list[Inspection]] = relationship(back_populates="road")
    potholes: Mapped[list[Pothole]] = relationship(back_populates="road")
