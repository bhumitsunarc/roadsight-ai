"""Computer vision service interfaces and DTOs (DB-decoupled)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.services.estimation.engine import EstimationRequest, EstimationResult

CVStatusLiteral = Literal["not_integrated", "operational"]


class CVServiceDescriptor(BaseModel):
    """Status descriptor for a CV pipeline component."""

    name: str
    status: CVStatusLiteral
    ready: bool
    target_stack: str
    message: str
    cv_auto_measure_ready: bool = False


class BoundingBox(BaseModel):
    """Normalized or pixel-space bounding box."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float
    confidence: float = Field(ge=0.0, le=1.0)
    label: str = "pothole"


class DetectionResult(BaseModel):
    """Output contract for pothole object detection."""

    status: CVStatusLiteral = "not_integrated"
    model_name: str
    detections: list[BoundingBox] = []
    image_width_px: int | None = None
    image_height_px: int | None = None
    metadata: dict[str, Any] = {}


class SegmentationMask(BaseModel):
    """Polygon/RLE segmentation mask for a detected pothole."""

    polygon_xy: list[tuple[float, float]] = []
    area_px: float | None = None
    confidence: float | None = None


class SegmentationResult(BaseModel):
    """Output contract for pothole instance segmentation."""

    status: CVStatusLiteral = "not_integrated"
    model_name: str
    masks: list[SegmentationMask] = []
    metadata: dict[str, Any] = {}


class DepthMapResult(BaseModel):
    """Output contract for monocular/stereo depth estimation."""

    status: CVStatusLiteral = "not_integrated"
    model_name: str
    depth_grid_m: list[list[float]] | None = None
    min_depth_m: float | None = None
    max_depth_m: float | None = None
    calibrated: bool = False
    metadata: dict[str, Any] = {}


class MeasurementResult(BaseModel):
    """Output contract for metric dimension & volume extraction."""

    status: CVStatusLiteral = "not_integrated"
    length_m: float | None = None
    width_m: float | None = None
    depth_m: float | None = None
    surface_area_m2: float | None = None
    volume_m3: float | None = None
    pixel_gsd_mm: float | None = None
    calibration_status: Literal["uncalibrated", "calibrated"] = "uncalibrated"
    verification_status: Literal["estimated", "physically_verified"] = "estimated"
    metadata: dict[str, Any] = {}


class MaterialEstimateFromCVResult(BaseModel):
    """Output contract bridging CV measurements to deterministic material estimation."""

    cv_auto_measure_ready: bool = False
    engine_operational: bool = True
    estimation: EstimationResult
    message: str


class PotholeDetectionService(ABC):
    """Abstract interface for pothole detection (target: Ultralytics YOLO)."""

    @abstractmethod
    def describe(self) -> CVServiceDescriptor:
        """Return honest capability descriptor."""

    @abstractmethod
    def detect(
        self,
        image_bytes: bytes,
        *,
        confidence_threshold: float = 0.25,
    ) -> DetectionResult:
        """Detect potholes in an image."""


class PotholeSegmentationService(ABC):
    """Abstract interface for pothole segmentation (target: YOLO-seg / SAM + OpenCV)."""

    @abstractmethod
    def describe(self) -> CVServiceDescriptor:
        """Return honest capability descriptor."""

    @abstractmethod
    def segment(
        self,
        image_bytes: bytes,
        *,
        bboxes: list[BoundingBox] | None = None,
    ) -> SegmentationResult:
        """Segment pothole boundaries in an image."""


class DepthEstimationService(ABC):
    """Abstract interface for monocular depth estimation (target: Depth Anything V2)."""

    @abstractmethod
    def describe(self) -> CVServiceDescriptor:
        """Return honest capability descriptor."""

    @abstractmethod
    def estimate_depth(
        self,
        image_bytes: bytes,
        *,
        mask: list[list[bool]] | None = None,
    ) -> DepthMapResult:
        """Estimate metric depth grid for an image."""


class MeasurementService(ABC):
    """Abstract interface for metric pothole sizing (target: OpenCV + depth integration)."""

    @abstractmethod
    def describe(self) -> CVServiceDescriptor:
        """Return honest capability descriptor."""

    @abstractmethod
    def measure(
        self,
        *,
        depth_grid_m: list[list[float]] | None = None,
        mask: list[list[bool]] | None = None,
        pixel_gsd_mm: float | None = None,
    ) -> MeasurementResult:
        """Compute physical pothole dimensions and volume."""


class MaterialEstimationService(ABC):
    """Abstract interface for turning pothole measurements into material estimates."""

    @abstractmethod
    def describe(self) -> CVServiceDescriptor:
        """Return honest capability descriptor."""

    @abstractmethod
    def estimate_from_measurement(
        self,
        request: EstimationRequest,
    ) -> MaterialEstimateFromCVResult:
        """Calculate deterministic material & cost requirements from dimensions."""
