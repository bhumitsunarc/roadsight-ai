"""Ultralytics YOLO pothole detection and instance segmentation pipeline."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException, ErrorCode
from app.core.logging import get_logger
from app.services.cv.evaluation import compute_iou
from app.services.cv.interfaces import (
    BoundingBox,
    CVServiceDescriptor,
    DetectionResult,
    PotholeDetectionService,
    PotholeSegmentationService,
    SegmentationMask,
    SegmentationResult,
)
from app.services.cv.preprocessing import preprocess_road_image
from app.services.cv.renderer import DetectedVisualInstance, render_annotated_image

logger = get_logger("app.services.cv.yolo")


class CVWeightsMissingError(AppException):
    """Raised when pothole-trained YOLO weights are not configured on disk."""

    def __init__(self, weights_path: str, model_name: str) -> None:
        super().__init__(
            f"Pothole-trained YOLO weights were not found at '{weights_path}'. "
            "RoadSight AI never fabricates detections or downloads generic COCO weights "
            "as a substitute. Supply fine-tuned pothole weights via YOLO_MODEL_PATH.",
            code=ErrorCode.AI_NOT_CONFIGURED,
            status_code=503,
            details={
                "weights_path": weights_path,
                "model_name": model_name,
                "status": "weights_missing",
            },
        )


class CVWeightsInvalidError(AppException):
    """Raised when loaded weights belong to an incompatible label set (e.g. COCO-80)."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code=ErrorCode.BAD_REQUEST,
            status_code=422,
            details=details or {},
        )


@dataclass(slots=True)
class YOLOInstanceResult:
    """Single detected pothole bounding box and optional segmentation polygon."""

    index: int
    label: str
    severity: str
    confidence: float
    x_min_px: float
    y_min_px: float
    x_max_px: float
    y_max_px: float
    x_min_norm: float
    y_min_norm: float
    x_max_norm: float
    y_max_norm: float
    area_px: float
    image_coverage_pct: float
    has_mask: bool
    polygon_xy: list[list[float]] = field(default_factory=list)
    polygon_normalized: list[list[float]] = field(default_factory=list)

    def to_bbox_json(self) -> dict[str, Any]:
        """Serialize both legacy normalized bbox fields and pixel box coordinates."""
        return {
            "x": round(self.x_min_norm, 5),
            "y": round(self.y_min_norm, 5),
            "width": round(max(0.0, self.x_max_norm - self.x_min_norm), 5),
            "height": round(max(0.0, self.y_max_norm - self.y_min_norm), 5),
            "x_min": round(self.x_min_norm, 5),
            "y_min": round(self.y_min_norm, 5),
            "x_max": round(self.x_max_norm, 5),
            "y_max": round(self.y_max_norm, 5),
            "x_min_px": round(self.x_min_px, 2),
            "y_min_px": round(self.y_min_px, 2),
            "x_max_px": round(self.x_max_px, 2),
            "y_max_px": round(self.y_max_px, 2),
            "area_px": round(self.area_px, 2),
            "image_coverage_pct": round(self.image_coverage_pct, 3),
        }

    def to_segmentation_json(self) -> dict[str, Any] | None:
        """Serialize segmentation mask polygon if segmentation weights produced a mask."""
        if not self.has_mask or not self.polygon_xy:
            return None
        return {
            "polygon_xy": self.polygon_xy,
            "polygon_normalized": self.polygon_normalized,
            "area_px": round(self.area_px, 2),
            "image_coverage_pct": round(self.image_coverage_pct, 3),
        }


@dataclass(slots=True)
class YOLOPipelineRunResult:
    """Complete single-image YOLO detection + segmentation + annotated PNG output."""

    model_name: str
    weights_path: str
    device: str
    half_precision: bool
    image_width_px: int
    image_height_px: int
    inference_time_ms: float
    detections: list[YOLOInstanceResult]
    annotated_image_bytes: bytes
    orientation_corrected: bool = False
    exif_metadata: dict[str, Any] = field(default_factory=dict)


def _to_python_rows(tensor_or_seq: Any) -> list[Any]:
    """Convert torch.Tensor / np.ndarray / list seamlessly to Python lists."""
    if tensor_or_seq is None:
        return []
    if hasattr(tensor_or_seq, "detach"):
        tensor_or_seq = tensor_or_seq.detach().cpu().numpy()
    if hasattr(tensor_or_seq, "tolist"):
        return list(tensor_or_seq.tolist())
    return list(tensor_or_seq)


def _polygon_area_px(points: list[list[float]]) -> float:
    """Compute polygon area using shoelace formula without heavy extra assumptions."""
    if len(points) < 3:
        return 0.0
    area = 0.0
    n = len(points)
    for idx in range(n):
        x1, y1 = points[idx]
        x2, y2 = points[(idx + 1) % n]
        area += (x1 * y2) - (x2 * y1)
    return abs(area) * 0.5


def _triage_severity_from_coverage(coverage_pct: float) -> str:
    """Visual screen-area severity heuristic (explicitly uncalibrated 2D triage only)."""
    if coverage_pct >= 12.0:
        return "critical"
    if coverage_pct >= 5.0:
        return "high"
    if coverage_pct >= 1.5:
        return "medium"
    return "low"


def _is_non_pavement_horizon_fp(original_rgb: Any, inst: YOLOInstanceResult) -> bool:
    """Suppress upper-horizon sky/tree-canopy false positives outside road pavement."""
    if inst.y_min_norm > 0.05 or inst.y_max_norm > 0.50:
        return False
    import cv2

    height, width = original_rgb.shape[:2]
    x1 = max(0, int(round(inst.x_min_px)))
    y1 = max(0, int(round(inst.y_min_px)))
    x2 = min(width, int(round(inst.x_max_px)))
    y2 = min(height, int(round(inst.y_max_px)))
    if x2 <= x1 or y2 <= y1:
        return False

    roi_rgb = original_rgb[y1:y2, x1:x2]
    hsv = cv2.cvtColor(roi_rgb, cv2.COLOR_RGB2HSV)
    green_frac = float(((hsv[:, :, 0] >= 30) & (hsv[:, :, 0] <= 92) & (hsv[:, :, 1] >= 30)).mean())
    sky_frac = float(
        (
            (hsv[:, :, 0] >= 93)
            & (hsv[:, :, 0] <= 135)
            & (hsv[:, :, 1] >= 30)
            & (hsv[:, :, 2] >= 140)
        ).mean()
    )
    return (green_frac + sky_frac) >= 0.16


class YOLOPotholeService(PotholeDetectionService, PotholeSegmentationService):
    """Concrete Ultralytics YOLO detection + segmentation service for road inspection images."""

    name = "YOLOPotholeService"
    target_stack = "Ultralytics YOLO (yolo11s-seg / yolov8s-seg) + OpenCV"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        yolo_model: Any | None = None,
        model_loader: Callable[[Path], Any] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._injected_model = yolo_model
        self._model_loader = model_loader
        self._model_lock = threading.Lock()
        self._loaded_model: Any | None = yolo_model
        self._loaded_weights_key: str | None = (
            "injected" if yolo_model is not None else None
        )

    @property
    def weights_path(self) -> Path:
        return Path(self.settings.YOLO_MODEL_PATH.strip() or "./storage/models/pothole-seg.pt")

    def is_ultralytics_installed(self) -> bool:
        try:
            import cv2  # noqa: F401
            import ultralytics  # noqa: F401

            return True
        except ImportError:
            return False

    def is_weights_available(self) -> bool:
        if self._injected_model is not None:
            return True
        path = self.weights_path
        return path.is_file() and path.stat().st_size > 0

    def resolve_device(self) -> tuple[str, bool]:
        """Resolve execution device (CUDA RTX GPU or CPU) and FP16 compatibility."""
        configured = (self.settings.YOLO_DEVICE or "auto").strip()
        if configured != "auto":
            use_half = (
                self.settings.YOLO_HALF_PRECISION
                and configured.lower() not in {"cpu", "mps"}
            )
            return configured, use_half

        try:
            import torch

            if torch.cuda.is_available():
                return "0", bool(self.settings.YOLO_HALF_PRECISION)
        except Exception:
            pass
        return "cpu", False

    def describe(self) -> CVServiceDescriptor:
        """Report honest operational readiness (operational ONLY if trained weights exist)."""
        installed = self.is_ultralytics_installed()
        weights_ready = self.is_weights_available()
        device, _ = self.resolve_device()

        if installed and weights_ready:
            return CVServiceDescriptor(
                name=self.name,
                status="operational",
                ready=True,
                target_stack=self.target_stack,
                message=(
                    f"Ultralytics YOLO weights ready at '{self.weights_path}' "
                    f"(device={device}). Depth/metric sizing remains uncalibrated."
                ),
                cv_auto_measure_ready=False,
            )

        if not installed:
            msg = (
                "Ultralytics/OpenCV dependencies are not installed; install optional 'cv' "
                "dependencies and supply pothole-trained weights."
            )
        else:
            msg = (
                f"YOLO inference code ready (device={device}), but pothole-trained weights "
                f"were not found at '{self.weights_path}'. Supply trained weights to enable."
            )

        return CVServiceDescriptor(
            name=self.name,
            status="not_integrated",
            ready=False,
            target_stack=self.target_stack,
            message=msg,
            cv_auto_measure_ready=False,
        )

    def _validate_model_labels(self, model: Any) -> None:
        names = getattr(model, "names", None)
        if not isinstance(names, dict) or not names:
            return
        lower_values = {str(v).strip().lower() for v in names.values()}
        pothole_markers = {"pothole", "potholes", "road_pothole", "road_damage", "crack", "patch"}
        if len(names) >= 80 and not (lower_values & pothole_markers):
            raise CVWeightsInvalidError(
                "Loaded YOLO weights appear to be general COCO-80 classes without a "
                "pothole class. Fine-tune YOLO on a pothole dataset (e.g. RDD2022 / Pothole-600) "
                "before enabling automated pothole detection.",
                details={"detected_class_count": len(names)},
            )

    def _get_or_load_model(self) -> Any:
        weights = self.weights_path
        weights_key = str(weights.resolve()) if weights.exists() else str(weights)

        if self._injected_model is not None:
            self._validate_model_labels(self._injected_model)
            return self._injected_model

        if not weights.is_file() or weights.stat().st_size == 0:
            raise CVWeightsMissingError(str(weights), self.settings.YOLO_MODEL_NAME)

        with self._model_lock:
            if self._loaded_model is not None and self._loaded_weights_key == weights_key:
                return self._loaded_model

            if self._model_loader is not None:
                model = self._model_loader(weights)
            else:
                from ultralytics import YOLO

                model = YOLO(str(weights))

            self._validate_model_labels(model)
            self._loaded_model = model
            self._loaded_weights_key = weights_key
            return model

    def _extract_instances(
        self,
        raw_results: Any,
        model: Any,
        width_px: int,
        height_px: int,
        *,
        offset_x: float = 0.0,
        offset_y: float = 0.0,
    ) -> list[YOLOInstanceResult]:
        first = raw_results[0] if raw_results else None
        names_map = getattr(first, "names", None) or getattr(model, "names", None) or {}
        boxes_obj = getattr(first, "boxes", None)
        masks_obj = getattr(first, "masks", None)

        xyxy_rows = (
            _to_python_rows(getattr(boxes_obj, "xyxy", None))
            if boxes_obj is not None
            else []
        )
        conf_rows = (
            _to_python_rows(getattr(boxes_obj, "conf", None))
            if boxes_obj is not None
            else []
        )
        cls_rows = (
            _to_python_rows(getattr(boxes_obj, "cls", None))
            if boxes_obj is not None
            else []
        )
        poly_rows = (
            _to_python_rows(getattr(masks_obj, "xy", None)) if masks_obj is not None else []
        )

        img_area = float(width_px * height_px)
        extracted: list[YOLOInstanceResult] = []
        for raw_idx, box in enumerate(xyxy_rows):
            x1 = float(box[0]) + offset_x
            y1 = float(box[1]) + offset_y
            x2 = float(box[2]) + offset_x
            y2 = float(box[3]) + offset_y
            x1 = max(0.0, min(float(width_px), x1))
            y1 = max(0.0, min(float(height_px), y1))
            x2 = max(x1, min(float(width_px), x2))
            y2 = max(y1, min(float(height_px), y2))

            score = float(conf_rows[raw_idx]) if raw_idx < len(conf_rows) else 0.0
            score = max(0.0, min(1.0, score))
            cls_id = int(cls_rows[raw_idx]) if raw_idx < len(cls_rows) else 0
            label_name = str(names_map.get(cls_id, "pothole")).strip() or "pothole"

            raw_poly = poly_rows[raw_idx] if raw_idx < len(poly_rows) else None
            poly_xy: list[list[float]] = []
            poly_norm: list[list[float]] = []
            has_mask = False
            if raw_poly is not None:
                pts = _to_python_rows(raw_poly)
                if len(pts) >= 3:
                    has_mask = True
                    poly_xy = [
                        [
                            round(max(0.0, min(float(width_px), float(pt[0]) + offset_x)), 2),
                            round(max(0.0, min(float(height_px), float(pt[1]) + offset_y)), 2),
                        ]
                        for pt in pts
                    ]
                    poly_norm = [
                        [
                            round(pt[0] / width_px, 5),
                            round(pt[1] / height_px, 5),
                        ]
                        for pt in poly_xy
                    ]

            box_area = max(0.0, (x2 - x1) * (y2 - y1))
            area_px = _polygon_area_px(poly_xy) if has_mask else box_area
            if area_px <= 0.0:
                area_px = box_area
            coverage_pct = (area_px / img_area * 100.0) if img_area > 0 else 0.0

            extracted.append(
                YOLOInstanceResult(
                    index=raw_idx + 1,
                    label=label_name[:64],
                    severity=_triage_severity_from_coverage(coverage_pct),
                    confidence=score,
                    x_min_px=x1,
                    y_min_px=y1,
                    x_max_px=x2,
                    y_max_px=y2,
                    x_min_norm=x1 / width_px,
                    y_min_norm=y1 / height_px,
                    x_max_norm=x2 / width_px,
                    y_max_norm=y2 / height_px,
                    area_px=area_px,
                    image_coverage_pct=coverage_pct,
                    has_mask=has_mask,
                    polygon_xy=poly_xy,
                    polygon_normalized=poly_norm,
                )
            )
        return extracted

    def _merge_multiscale_instances(
        self,
        candidates: list[YOLOInstanceResult],
        *,
        iou_threshold: float,
    ) -> list[YOLOInstanceResult]:
        """Deduplicate overlapping multi-scale detections via class-aware NMS."""
        ordered = sorted(candidates, key=lambda item: item.confidence, reverse=True)
        kept: list[YOLOInstanceResult] = []
        for cand in ordered:
            cand_box = (cand.x_min_px, cand.y_min_px, cand.x_max_px, cand.y_max_px)
            suppressed = False
            for existing in kept:
                if existing.label.lower() != cand.label.lower():
                    continue
                other_box = (
                    existing.x_min_px,
                    existing.y_min_px,
                    existing.x_max_px,
                    existing.y_max_px,
                )
                if compute_iou(cand_box, other_box) >= iou_threshold:
                    suppressed = True
                    break
                # Suppress tile-clipped fragments substantially contained inside an existing box
                ix1 = max(cand.x_min_px, existing.x_min_px)
                iy1 = max(cand.y_min_px, existing.y_min_px)
                ix2 = min(cand.x_max_px, existing.x_max_px)
                iy2 = min(cand.y_max_px, existing.y_max_px)
                inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                cand_area = max(
                    1.0, (cand.x_max_px - cand.x_min_px) * (cand.y_max_px - cand.y_min_px)
                )
                other_area = max(
                    1.0,
                    (existing.x_max_px - existing.x_min_px)
                    * (existing.y_max_px - existing.y_min_px),
                )
                if (inter / min(cand_area, other_area)) >= 0.80:
                    suppressed = True
                    break
            if not suppressed:
                kept.append(cand)
        for sorted_idx, inst in enumerate(kept, start=1):
            inst.index = sorted_idx
        return kept

    def detect_and_segment(
        self,
        image_bytes: bytes,
        *,
        confidence_threshold: float | None = None,
        iou_threshold: float | None = None,
    ) -> YOLOPipelineRunResult:
        """Preprocess image, run YOLO detection/segmentation, and render annotated PNG."""
        prep = preprocess_road_image(image_bytes, apply_clahe=False)
        model = self._get_or_load_model()

        conf = (
            float(confidence_threshold)
            if confidence_threshold is not None
            else float(self.settings.YOLO_CONFIDENCE_THRESHOLD)
        )
        iou = (
            float(iou_threshold)
            if iou_threshold is not None
            else float(self.settings.YOLO_IOU_THRESHOLD)
        )
        device, use_half = self.resolve_device()

        scales = (
            list(dict.fromkeys([int(self.settings.YOLO_IMAGE_SIZE), 416, 320]))
            if self.settings.YOLO_MULTI_SCALE
            else [int(self.settings.YOLO_IMAGE_SIZE)]
        )

        all_candidates: list[YOLOInstanceResult] = []
        predict_base_kwargs: dict[str, Any] = {
            "conf": conf,
            "iou": iou,
            "device": device,
            "verbose": False,
        }
        if use_half:
            predict_base_kwargs["half"] = True

        start_t = time.perf_counter()
        for scale in scales:
            raw_results = model.predict(
                source=prep.inference_bgr,
                imgsz=scale,
                **predict_base_kwargs,
            )
            all_candidates.extend(
                self._extract_instances(raw_results, model, prep.width_px, prep.height_px)
            )

        # Road-corridor tiled pass recovers distant/midground clusters on wide road scenes
        if (
            self.settings.YOLO_TILED_INFERENCE
            and self._injected_model is None
            and prep.width_px >= 240
            and prep.height_px >= 180
        ):
            w, h = prep.width_px, prep.height_px
            tile_specs = [
                (int(w * 0.15), int(h * 0.25), int(w * 0.85), int(h * 0.85)),  # mid-road cluster
                (0, int(h * 0.35), int(w * 0.55), h),                          # lower-left lane
                (int(w * 0.45), int(h * 0.35), w, h),                          # lower-right lane
            ]
            for tx1, ty1, tx2, ty2 in tile_specs:
                if (tx2 - tx1) < 96 or (ty2 - ty1) < 96:
                    continue
                tile_bgr = prep.inference_bgr[ty1:ty2, tx1:tx2]
                tile_results = model.predict(
                    source=tile_bgr,
                    imgsz=int(self.settings.YOLO_IMAGE_SIZE),
                    **predict_base_kwargs,
                )
                all_candidates.extend(
                    self._extract_instances(
                        tile_results,
                        model,
                        prep.width_px,
                        prep.height_px,
                        offset_x=float(tx1),
                        offset_y=float(ty1),
                    )
                )

        # Dark/shadowed road images benefit from an adaptive CLAHE rescue pass
        if prep.mean_luma < 85.0:
            clahe_prep = preprocess_road_image(image_bytes, apply_clahe=True)
            clahe_results = model.predict(
                source=clahe_prep.inference_bgr,
                imgsz=320 if self.settings.YOLO_MULTI_SCALE else int(self.settings.YOLO_IMAGE_SIZE),
                **predict_base_kwargs,
            )
            all_candidates.extend(
                self._extract_instances(clahe_results, model, prep.width_px, prep.height_px)
            )

        elapsed_ms = (time.perf_counter() - start_t) * 1000.0
        merged = self._merge_multiscale_instances(all_candidates, iou_threshold=iou)
        instances = [
            inst
            for inst in merged
            if not _is_non_pavement_horizon_fp(prep.original_rgb, inst)
        ]
        for sorted_idx, inst in enumerate(instances, start=1):
            inst.index = sorted_idx

        visuals = [
            DetectedVisualInstance(
                index=inst.index,
                label=inst.label,
                confidence=inst.confidence,
                severity=inst.severity,
                x_min=inst.x_min_px,
                y_min=inst.y_min_px,
                x_max=inst.x_max_px,
                y_max=inst.y_max_px,
                polygon_xy=[(p[0], p[1]) for p in inst.polygon_xy] if inst.has_mask else None,
            )
            for inst in instances
        ]
        annotated_bytes = render_annotated_image(prep.original_rgb, visuals)

        return YOLOPipelineRunResult(
            model_name=self.settings.YOLO_MODEL_NAME,
            weights_path=str(self.weights_path),
            device=device,
            half_precision=use_half,
            image_width_px=prep.width_px,
            image_height_px=prep.height_px,
            inference_time_ms=round(elapsed_ms, 2),
            detections=instances,
            annotated_image_bytes=annotated_bytes,
            orientation_corrected=prep.orientation_corrected,
            exif_metadata=prep.exif_metadata,
        )

    def detect(
        self,
        image_bytes: bytes,
        *,
        confidence_threshold: float = 0.25,
    ) -> DetectionResult:
        """Implement PotholeDetectionService contract using YOLO."""
        run = self.detect_and_segment(image_bytes, confidence_threshold=confidence_threshold)
        boxes = [
            BoundingBox(
                x_min=round(d.x_min_norm, 5),
                y_min=round(d.y_min_norm, 5),
                x_max=round(d.x_max_norm, 5),
                y_max=round(d.y_max_norm, 5),
                confidence=d.confidence,
                label=d.label,
            )
            for d in run.detections
        ]
        return DetectionResult(
            status="operational",
            model_name=run.model_name,
            detections=boxes,
            image_width_px=run.image_width_px,
            image_height_px=run.image_height_px,
            metadata={
                "device": run.device,
                "inference_time_ms": run.inference_time_ms,
            },
        )

    def segment(
        self,
        image_bytes: bytes,
        *,
        bboxes: list[BoundingBox] | None = None,
    ) -> SegmentationResult:
        """Implement PotholeSegmentationService contract using YOLO-seg."""
        _ = bboxes
        run = self.detect_and_segment(image_bytes)
        masks = [
            SegmentationMask(
                polygon_xy=[(p[0], p[1]) for p in d.polygon_xy],
                area_px=round(d.area_px, 2),
                confidence=d.confidence,
            )
            for d in run.detections
            if d.has_mask
        ]
        return SegmentationResult(
            status="operational",
            model_name=run.model_name,
            masks=masks,
            metadata={
                "device": run.device,
                "inference_time_ms": run.inference_time_ms,
                "total_detections": len(run.detections),
            },
        )
