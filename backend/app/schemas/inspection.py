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
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
    captured_at: datetime | None = None
    calibration_status: str = "uncalibrated"
    annotated_image_url: str | None = None
    detection_status: str = "pending"
    detection_error: str | None = None
    cv_model_name: str | None = None
    inference_time_ms: float | None = None
    detected_count: int = 0
    last_detected_at: datetime | None = None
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
    detection_index: int | None = None
    bbox_json: dict[str, Any] | None = None
    segmentation_polygon_json: list[Any] | dict[str, Any] | None = None
    latitude: float | None = None
    longitude: float | None = None
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
    gps_is_approximate: bool = False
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
    gps_source: str = Field(default="manual", max_length=32)
    gps_accuracy_m: float | None = Field(default=None, ge=0.0)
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
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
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
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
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
    latitude: float | None = None
    longitude: float | None = None
    gps_source: str = "none"
    gps_accuracy_m: float | None = None


class AnalyzedMaterialItem(BaseModel):
    """Deterministic material calculation item produced after image or manual analysis."""

    material_code: str
    material_name: str
    role: Literal["primary_fill", "bonding_coat", "base_layer"]
    calculation_basis: Literal["compacted_volume", "treated_surface_area"] = "compacted_volume"
    layer_thickness_m: float | None = None
    treated_area_m2: float | None = None
    application_rate_kg_m2: float | None = None
    mass_kg: float = Field(ge=0.0)
    mass_tonnes: float = Field(ge=0.0)
    volume_m3: float = Field(ge=0.0)
    compacted_density_kg_m3: float = Field(gt=0.0)
    compaction_allowance_pct: float = Field(ge=0.0)
    wastage_allowance_pct: float = Field(ge=0.0)
    applicable_allowance_factor: float = Field(ge=1.0)
    base_mass_kg: float = Field(ge=0.0, default=0.0)
    price_per_kg: float = Field(ge=0.0)
    price_available: bool = True
    is_indicative_price: bool = True
    price_source: str = "Catalog Indicative Default"
    estimated_cost: float = Field(ge=0.0)
    currency: str = "USD"
    formula: str = ""
    suitability_reason: str = ""


class AnalyzedMeasurementSummary(BaseModel):
    """Geometric dimensions and provenance metadata stored with each logged pothole."""

    length_m: float = Field(gt=0.0)
    width_m: float = Field(gt=0.0)
    depth_m: float = Field(gt=0.0)
    surface_area_m2: float = Field(gt=0.0)
    volume_m3: float = Field(gt=0.0)
    shape_mode: Literal[
        "rectangular", "elliptical", "bowl_paraboloid", "cross_section", "pixel_depth_grid"
    ]
    measurement_source: str = "ai_uncalibrated_rgb"
    verification_status: str = "estimated"
    calibration_status: str = "uncalibrated"
    calibration_method: str | None = None
    calibration_reference: str | None = None
    is_manually_verified: bool = False
    measurement_confidence: float = Field(default=0.4, ge=0.0, le=1.0)
    volume_formula: str = ""


class RagCitationSummary(BaseModel):
    """Grounded repair guideline snippet retrieved from knowledge_documents."""

    document_id: str
    document_title: str
    source_filename: str
    content: str
    score: float = Field(ge=0.0, le=1.0)


class DetectedPotholeItem(BaseModel):
    """Serialized pothole detection and segmentation polygon returned by YOLO."""

    pothole_id: UUID
    index: int = Field(ge=1)
    label: str
    severity: str
    confidence_score: float | None = None
    detection_source: str
    bbox_json: dict[str, Any] | None = None
    segmentation_polygon_json: list[Any] | dict[str, Any] | None = None
    has_mask: bool = False


class PotholeAnalysisBreakdownItem(BaseModel):
    """Individual pothole sizing & material summary inside a multi-pothole inspection."""

    pothole_id: UUID
    index: int = Field(ge=1)
    label: str
    severity: str
    confidence_score: float | None = None
    length_m: float
    width_m: float
    depth_m: float
    surface_area_m2: float
    volume_m3: float
    total_mass_kg: float
    estimated_cost: float
    currency: str = "USD"
    primary_material_name: str = ""


class ImageDetectionRequest(BaseModel):
    """Optional overrides when triggering YOLO detection/segmentation on an image."""

    confidence_threshold: float | None = Field(default=None, ge=0.05, le=0.99)
    iou_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    force_reprocess: bool = False


class ImageDetectionResponse(BaseModel):
    """Detection status, annotated image URL, and multi-pothole results for an image."""

    inspection_id: UUID
    image_id: UUID
    detection_status: str
    error_message: str | None = None
    reused_existing: bool = False
    original_image_url: str
    annotated_image_url: str | None = None
    model_name: str | None = None
    device: str | None = None
    inference_time_ms: float | None = None
    image_width_px: int | None = None
    image_height_px: int | None = None
    detected_count: int = 0
    detections: list[DetectedPotholeItem] = Field(default_factory=list)


class PotholeImageAnalysisResponse(BaseModel):
    """Output of photo upload -> RAG lookup -> Vision AI -> material calc -> log & report."""

    inspection_id: UUID
    image_id: UUID
    image_url: str
    pothole_id: UUID | None = None
    measurement_id: UUID | None = None
    estimate_id: UUID | None = None
    report_id: UUID | None = None
    pothole_detected: bool
    damage_type: str
    severity: Literal["critical", "high", "medium", "low"]
    confidence_score: float = Field(ge=0.0, le=1.0)
    measurement_confidence: float = Field(default=0.4, ge=0.0, le=1.0)
    recommended_method: str = ""
    condition_summary: str
    material_rationale: str
    recommendation_reasons: list[str] = Field(default_factory=list)
    excluded_materials: list[dict[str, str]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    recommended_repair_steps: list[str] = Field(default_factory=list)
    measurements: AnalyzedMeasurementSummary | None = None
    materials: list[AnalyzedMaterialItem] = Field(default_factory=list)
    total_mass_kg: float = Field(ge=0.0)
    total_estimated_cost: float = Field(ge=0.0)
    currency: str = "USD"
    rag_context_used: bool = False
    rag_citations: list[RagCitationSummary] = Field(default_factory=list)
    model_used: str | None = None
    annotated_image_url: str | None = None
    yolo_status: str | None = None
    yolo_detected_count: int | None = None
    yolo_detections: list[DetectedPotholeItem] = Field(default_factory=list)
    total_potholes: int = 1
    estimated_pothole_count: int = 1
    pothole_breakdown: list[PotholeAnalysisBreakdownItem] = Field(default_factory=list)
    gps_latitude: float | None = None
    gps_longitude: float | None = None
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
    gps_is_approximate: bool = False

