"""InspectionImage ORM model (metadata-only; binaries live in StorageBackend)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONDict, SpatialGeometry

if TYPE_CHECKING:
    from app.models.inspection import Inspection
    from app.models.pothole import Pothole


class InspectionImage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Metadata for uploaded road inspection images/videos stored in object storage."""

    __tablename__ = "inspection_images"
    __table_args__ = (
        CheckConstraint("file_size_bytes >= 0", name="file_size_non_negative"),
        CheckConstraint("media_type IN ('image', 'video')", name="valid_media_type"),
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

    inspection_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("inspections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    media_type: Mapped[str] = mapped_column(String(16), default="image", nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_backend: Mapped[str] = mapped_column(String(32), default="local", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_source: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    gps_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    geom: Mapped[Any | None] = mapped_column(
        SpatialGeometry(geometry_type="POINT", srid=4326), nullable=True
    )
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    calibration_status: Mapped[str] = mapped_column(
        String(32), default="uncalibrated", nullable=False
    )
    exif_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONDict(), nullable=True)

    # CV Detection & Annotated Image Metadata (annotated binaries live in StorageBackend)
    annotated_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    detection_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )
    detection_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    cv_model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    inference_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_detected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    inspection: Mapped[Inspection] = relationship(back_populates="images")
    potholes: Mapped[list[Pothole]] = relationship(back_populates="image")
