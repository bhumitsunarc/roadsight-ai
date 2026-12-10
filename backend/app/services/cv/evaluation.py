"""Validation and IoU-based evaluation utilities for YOLO pothole models."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class BoxPrediction:
    """Single predicted detection box for evaluation."""

    image_id: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    confidence: float
    label: str = "pothole"


@dataclass(slots=True)
class BoxGroundTruth:
    """Single ground-truth box annotation for evaluation."""

    image_id: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    label: str = "pothole"


@dataclass(slots=True)
class DetectionEvaluationReport:
    """Honest precision, recall, F1, AP, TP/FP/FN, and latency summary."""

    iou_threshold: float
    total_images: int
    total_ground_truths: int
    total_predictions: int
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    average_precision: float
    mean_iou_tp: float | None = None
    mean_inference_ms: float | None = None
    notes: list[str] = field(default_factory=list)


def compute_iou(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> float:
    """Compute intersection-over-union for two (x_min, y_min, x_max, y_max) boxes."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)
    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter_area
    if union <= 0.0:
        return 0.0
    return inter_area / union


def _compute_all_point_ap(recalls: list[float], precisions: list[float]) -> float:
    """Compute all-point interpolated Average Precision (COCO / PASCAL VOC 2010+)."""
    if not recalls:
        return 0.0
    mrec = [0.0, *recalls, 1.0]
    mpre = [0.0, *precisions, 0.0]
    for idx in range(len(mpre) - 2, -1, -1):
        mpre[idx] = max(mpre[idx], mpre[idx + 1])
    ap = 0.0
    for idx in range(1, len(mrec)):
        if mrec[idx] != mrec[idx - 1]:
            ap += (mrec[idx] - mrec[idx - 1]) * mpre[idx]
    return ap


def evaluate_predictions_against_ground_truth(
    predictions: Sequence[BoxPrediction],
    ground_truths: Sequence[BoxGroundTruth],
    *,
    iou_threshold: float = 0.5,
    inference_times_ms: Sequence[float] | None = None,
) -> DetectionEvaluationReport:
    """Evaluate predicted pothole bounding boxes against labeled ground-truth boxes."""
    if not (0.0 < iou_threshold <= 1.0):
        raise ValueError("iou_threshold must be in (0, 1].")

    gt_by_image: dict[str, list[tuple[int, BoxGroundTruth]]] = {}
    for idx, gt in enumerate(ground_truths):
        gt_by_image.setdefault(gt.image_id, []).append((idx, gt))

    sorted_preds = sorted(predictions, key=lambda p: p.confidence, reverse=True)
    matched_gt_indices: set[int] = set()
    tp_flags: list[int] = []
    fp_flags: list[int] = []
    matched_ious: list[float] = []

    for pred in sorted_preds:
        candidates = gt_by_image.get(pred.image_id, [])
        best_iou = 0.0
        best_gt_idx: int | None = None
        for gt_idx, gt in candidates:
            if gt_idx in matched_gt_indices:
                continue
            iou = compute_iou(
                (pred.x_min, pred.y_min, pred.x_max, pred.y_max),
                (gt.x_min, gt.y_min, gt.x_max, gt.y_max),
            )
            if iou >= iou_threshold and iou > best_iou:
                best_iou = iou
                best_gt_idx = gt_idx

        if best_gt_idx is not None:
            matched_gt_indices.add(best_gt_idx)
            tp_flags.append(1)
            fp_flags.append(0)
            matched_ious.append(best_iou)
        else:
            tp_flags.append(0)
            fp_flags.append(1)

    total_gt = len(ground_truths)
    total_preds = len(sorted_preds)
    tp = sum(tp_flags)
    fp = sum(fp_flags)
    fn = max(0, total_gt - tp)

    cum_tp = 0
    cum_fp = 0
    recalls: list[float] = []
    precisions: list[float] = []
    for t_flag, f_flag in zip(tp_flags, fp_flags, strict=True):
        cum_tp += t_flag
        cum_fp += f_flag
        recalls.append(cum_tp / total_gt if total_gt > 0 else 0.0)
        precisions.append(cum_tp / (cum_tp + cum_fp) if (cum_tp + cum_fp) > 0 else 0.0)

    precision = tp / total_preds if total_preds > 0 else 0.0
    recall = tp / total_gt if total_gt > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    ap = _compute_all_point_ap(recalls, precisions)
    mean_iou = (sum(matched_ious) / len(matched_ious)) if matched_ious else None
    mean_ms = (
        (sum(inference_times_ms) / len(inference_times_ms))
        if inference_times_ms
        else None
    )

    image_ids = {gt.image_id for gt in ground_truths} | {p.image_id for p in predictions}
    return DetectionEvaluationReport(
        iou_threshold=iou_threshold,
        total_images=len(image_ids),
        total_ground_truths=total_gt,
        total_predictions=total_preds,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1_score=round(f1, 4),
        average_precision=round(ap, 4),
        mean_iou_tp=round(mean_iou, 4) if mean_iou is not None else None,
        mean_inference_ms=round(mean_ms, 2) if mean_ms is not None else None,
    )


def evaluate_yolo_dataset(
    weights_path: str | Path,
    data_yaml_path: str | Path,
    *,
    imgsz: int = 640,
    conf: float = 0.25,
    iou: float = 0.45,
    device: str = "auto",
) -> dict[str, Any]:
    """Run Ultralytics YOLO `.val()` against an actual labeled pothole dataset.

    Never fabricates numbers: raises FileNotFoundError if weights or dataset YAML are absent.
    """
    weights = Path(weights_path)
    dataset = Path(data_yaml_path)
    if not weights.is_file():
        raise FileNotFoundError(
            f"Pothole-trained YOLO weights file not found at '{weights}'. "
            "Supply trained pothole weights before running validation."
        )
    if not dataset.is_file():
        raise FileNotFoundError(
            f"Validation dataset YAML not found at '{dataset}'. "
            "Supply a YOLO-format pothole dataset YAML to measure mAP/Precision/Recall."
        )

    import torch
    from ultralytics import YOLO

    resolved_device = (
        ("0" if torch.cuda.is_available() else "cpu")
        if device == "auto"
        else device
    )
    model = YOLO(str(weights))
    metrics = model.val(
        data=str(dataset),
        imgsz=imgsz,
        conf=conf,
        iou=iou,
        device=resolved_device,
        verbose=False,
    )
    box_metrics = getattr(metrics, "box", None)
    seg_metrics = getattr(metrics, "seg", None)
    speed = getattr(metrics, "speed", {}) or {}

    return {
        "weights": str(weights),
        "dataset": str(dataset),
        "device": resolved_device,
        "box_precision": float(getattr(box_metrics, "mp", 0.0)) if box_metrics else None,
        "box_recall": float(getattr(box_metrics, "mr", 0.0)) if box_metrics else None,
        "box_map50": float(getattr(box_metrics, "map50", 0.0)) if box_metrics else None,
        "box_map50_95": float(getattr(box_metrics, "map", 0.0)) if box_metrics else None,
        "mask_precision": float(getattr(seg_metrics, "mp", 0.0)) if seg_metrics else None,
        "mask_recall": float(getattr(seg_metrics, "mr", 0.0)) if seg_metrics else None,
        "mask_map50": float(getattr(seg_metrics, "map50", 0.0)) if seg_metrics else None,
        "mask_map50_95": float(getattr(seg_metrics, "map", 0.0)) if seg_metrics else None,
        "inference_ms_per_image": (
            float(speed.get("inference", 0.0)) if isinstance(speed, dict) else None
        ),
    }
