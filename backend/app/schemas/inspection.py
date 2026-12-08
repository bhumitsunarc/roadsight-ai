"""Pydantic v2 schemas for inspections and media uploads."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBaseSchema

InspectionStatus = Literal["pending", "uploaded", "processing", "completed", "failed"]
CaptureSource = Literal["dashcam", "drone", "mobile", "manual_upload"]
MediaType = Literal["image", "video"]
CVPipelineStatus = Literal["queued_stub", "not_integrated"]


class InspectionImageRead(ORMBaseSchema):
    """Serialized inspection image/video metadata (binaries live in StorageBackend)."""

    id: UUID
    inspection_id: UUID
    media_type: MediaType
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    storage_backend: str
    storage_key: str
    download_url_hint: str
    width_px: int | None = None
    height_px: int | None = None
    duration_seconds: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    captured_at: datetime | None = None
    calibration_status: str = "uncalibrated"
    created_at: datetime


class PotholeSummary(ORMBaseSchema):
    """Nested pothole summary attached to inspection detail responses."""

    id: UUID
    inspection_id: UUID
    image_id: UUID | None = None
    road_id: UUID | None = None
    label: str
    severity: str
    confidence_score: float | None = None
    detection_source: str
    bbox_json: dict[str, Any] | None = None
    segmentation_polygon_json: list[Any] | dict[str, Any] | None = None
    latitude: float | None = None
    longitude: float | None = None
    repair_status: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class InspectionCreateRequest(BaseModel):
    """Request payload for POST /api/v1/inspections."""

    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    project_id: UUID | None = None
    road_id: UUID | None = None
    road_name_snapshot: str | None = Field(default=None, max_length=200)
    inspector_name: str | None = Field(default=None, max_length=120)
    capture_source: CaptureSource = "manual_upload"
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    captured_at: datetime | None = None
    weather_conditions: str | None = Field(default=None, max_length=100)
    metadata_json: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 3:
            raise ValueError("title must contain at least 3 non-whitespace characters.")
        return stripped


class InspectionSummary(ORMBaseSchema):
    """Summary inspection row returned inside paginated GET /api/v1/inspections."""

    id: UUID
    title: str
    road_id: UUID | None = None
    project_id: UUID | None = None
    road_name_snapshot: str | None = None
    inspector_name: str | None = None
    status: str
    capture_source: str
    captured_at: datetime | None = None
    latitude: float | None = None
    longitude: float | None = None
    image_count: int = 0
    pothole_count: int = 0
    created_at: datetime
    updated_at: datetime


class InspectionListResponse(BaseModel):
    """Paginated inspection list returned by GET /api/v1/inspections."""

    items: list[InspectionSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class InspectionDetailResponse(ORMBaseSchema):
    """Full inspection record with nested images and potholes."""

    id: UUID
    project_id: UUID | None = None
    road_id: UUID | None = None
    created_by_id: UUID | None = None
    title: str
    description: str | None = None
    road_name_snapshot: str | None = None
    inspector_name: str | None = None
    status: str
    capture_source: str
    latitude: float | None = None
    longitude: float | None = None
    geometry_geojson: dict[str, Any] | None = None
    weather_conditions: str | None = None
    captured_at: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    images: list[InspectionImageRead] = Field(default_factory=list)
    potholes: list[PotholeSummary] = Field(default_factory=list)
    pothole_count: int = 0
    estimate_count: int = 0
    created_at: datetime
    updated_at: datetime


class InspectionUploadResponse(BaseModel):
    """Upload confirmation returned by POST /api/v1/inspections/upload."""

    inspection_id: UUID
    image_id: UUID
    media_type: MediaType
    original_filename: str
    mime_type: str
    file_size_bytes: int = Field(ge=1)
    sha256_checksum: str
    storage_backend: str
    storage_key: str
    status: str
    cv_pipeline_status: CVPipelineStatus
