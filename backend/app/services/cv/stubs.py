"""Honest non-fabricating CV service stubs and deterministic bridge."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import AppException, ErrorCode
from app.services.cv.interfaces import (
    BoundingBox,
    CVServiceDescriptor,
    DepthEstimationService,
    DepthMapResult,
    DetectionResult,
    MaterialEstimateFromCVResult,
    MaterialEstimationService,
    MeasurementResult,
    MeasurementService,
    PotholeDetectionService,
    PotholeSegmentationService,
    SegmentationResult,
)
from app.services.estimation.depth_integration import integrate_depth_grid
from app.services.estimation.engine import (
    EstimationRequest,
    MaterialEstimationEngine,
    _round_positive,
)


class CVModelNotIntegratedError(AppException):
    """Raised when an unintegrated CV model stub is invoked."""

    status: str = "not_integrated"

    def __init__(self, service_name: str, target_stack: str) -> None:
        super().__init__(
            f"{service_name} is not integrated in this milestone (target stack: {target_stack}). "
            "No model weights are auto-downloaded and no synthetic detections are fabricated.",
            code=ErrorCode.BAD_REQUEST,
            status_code=501,
            details={
                "service": service_name,
                "status": "not_integrated",
                "target_stack": target_stack,
            },
        )


class StubPotholeDetectionService(PotholeDetectionService):
    """Honest stub for Ultralytics YOLO pothole detection."""

    name = "PotholeDetectionService"
    target_stack = "Ultralytics YOLO"

    def describe(self) -> CVServiceDescriptor:
        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            target_stack=self.target_stack,
            message=(
                "YOLO detection weights are not integrated; interface prepared for "
                "future Ultralytics inference without auto-downloading weights."
            ),
        )

    def detect(
        self,
        image_bytes: bytes,
        *,
        confidence_threshold: float = 0.25,
    ) -> DetectionResult:
        raise CVModelNotIntegratedError(self.name, self.target_stack)


class StubPotholeSegmentationService(PotholeSegmentationService):
    """Honest stub for YOLO-seg / SAM + OpenCV segmentation."""

    name = "PotholeSegmentationService"
    target_stack = "YOLO-seg / SAM + OpenCV"

    def describe(self) -> CVServiceDescriptor:
        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            target_stack=self.target_stack,
            message=(
                "Instance segmentation model is not integrated; polygon extraction "
                "awaits YOLO-seg/SAM weights."
            ),
        )

    def segment(
        self,
        image_bytes: bytes,
        *,
        bboxes: list[BoundingBox] | None = None,
    ) -> SegmentationResult:
        raise CVModelNotIntegratedError(self.name, self.target_stack)


class StubDepthEstimationService(DepthEstimationService):
    """Honest stub for Depth Anything V2 monocular depth estimation."""

    name = "DepthEstimationService"
    target_stack = "Depth Anything V2"

    def describe(self) -> CVServiceDescriptor:
        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            target_stack=self.target_stack,
            message=(
                "Depth Anything V2 weights are not integrated; metric depth map "
                "estimation is prepared behind this interface."
            ),
        )

    def estimate_depth(
        self,
        image_bytes: bytes,
        *,
        mask: list[list[bool]] | None = None,
    ) -> DepthMapResult:
        raise CVModelNotIntegratedError(self.name, self.target_stack)


class StubMeasurementService(MeasurementService):
    """CV calibration stub that delegates explicit depth grids to deterministic integration."""

    name = "MeasurementService"
    target_stack = "OpenCV camera calibration + depth_integration.py"

    def describe(self) -> CVServiceDescriptor:
        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            target_stack=self.target_stack,
            message=(
                "Automated OpenCV camera calibration is not integrated; manual or "
                "calibrated pixel depth grids can still be integrated deterministically."
            ),
        )

    def measure(
        self,
        *,
        depth_grid_m: list[list[float]] | None = None,
        mask: list[list[bool]] | None = None,
        pixel_gsd_mm: float | None = None,
    ) -> MeasurementResult:
        if depth_grid_m is not None and pixel_gsd_mm is not None:
            integrated = integrate_depth_grid(depth_grid_m, pixel_gsd_mm, mask=mask)
            return MeasurementResult(
                status="not_integrated",
                length_m=_round_positive(integrated.bounding_length_m, 6),
                width_m=_round_positive(integrated.bounding_width_m, 6),
                depth_m=_round_positive(integrated.max_depth_m, 6),
                surface_area_m2=_round_positive(integrated.surface_area_m2, 6),
                volume_m3=_round_positive(integrated.volume_m3, 6),
                pixel_gsd_mm=pixel_gsd_mm,
                calibration_status="uncalibrated",
                verification_status="estimated",
                metadata={
                    "integration_method": "pixel_depth_grid",
                    "masked_cell_count": integrated.masked_cell_count,
                    "cv_calibration_integrated": False,
                },
            )
        raise CVModelNotIntegratedError(self.name, self.target_stack)


class DeterministicMaterialEstimationService(MaterialEstimationService):
    """Bridges CV measurement inputs to the deterministic MaterialEstimationEngine."""

    name = "MaterialEstimationService"
    target_stack = "Deterministic MaterialEstimationEngine (Python)"

    def __init__(self, engine: MaterialEstimationEngine | None = None) -> None:
        self._engine = engine or MaterialEstimationEngine()

    def describe(self) -> CVServiceDescriptor:
        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            cv_auto_measure_ready=False,
            target_stack=self.target_stack,
            message=(
                "Deterministic MaterialEstimationEngine is operational for explicit "
                "dimensions; automated CV measurement feed is not_integrated."
            ),
        )

    def estimate_from_measurement(
        self,
        request: EstimationRequest,
    ) -> MaterialEstimateFromCVResult:
        result = self._engine.calculate(request)
        return MaterialEstimateFromCVResult(
            cv_auto_measure_ready=False,
            engine_operational=True,
            estimation=result,
            message=(
                "Calculated deterministically via MaterialEstimationEngine; "
                "automated CV auto-measurement is not yet integrated."
            ),
        )


def get_cv_service_statuses(yolo_service: Any | None = None) -> list[dict[str, object]]:
    """Return status descriptors for all 5 CV service interfaces."""
    if yolo_service is not None:
        yolo_desc = yolo_service.describe().model_dump()
        det_desc = {**yolo_desc, "name": "PotholeDetectionService"}
        seg_desc = {**yolo_desc, "name": "PotholeSegmentationService"}
        remaining = [
            StubDepthEstimationService().describe().model_dump(),
            StubMeasurementService().describe().model_dump(),
            DeterministicMaterialEstimationService().describe().model_dump(),
        ]
        return [det_desc, seg_desc, *remaining]

    services = [
        StubPotholeDetectionService(),
        StubPotholeSegmentationService(),
        StubDepthEstimationService(),
        StubMeasurementService(),
        DeterministicMaterialEstimationService(),
    ]
    return [service.describe().model_dump() for service in services]
