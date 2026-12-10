"""Annotated output image renderer for YOLO bounding boxes and segmentation masks."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class DetectedVisualInstance:
    """Single detected pothole instance prepared for image overlay rendering."""

    index: int
    label: str
    confidence: float
    severity: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    polygon_xy: list[tuple[float, float]] | None = None


_SEVERITY_BGR: dict[str, tuple[int, int, int]] = {
    "critical": (38, 38, 220),  # #DC2626 crimson
    "high": (11, 119, 217),     # #D9770B amber-orange
    "medium": (233, 165, 14),   # #0EA5E9 engineering cyan-blue
    "low": (74, 163, 22),       # #16A34A green
}


def render_annotated_image(
    original_rgb: Any,
    detections: Sequence[DetectedVisualInstance],
    *,
    mask_alpha: float = 0.28,
) -> bytes:
    """Draw segmentation polygons, bounding boxes, and confidence labels onto an image.

    Returns PNG-encoded image bytes ready to store in StorageBackend.
    """
    import cv2
    import numpy as np

    canvas = cv2.cvtColor(original_rgb, cv2.COLOR_RGB2BGR)
    overlay = canvas.copy()
    height, width = canvas.shape[:2]
    stroke = max(2, int(round(min(width, height) * 0.0035)))
    font_scale = max(0.45, min(0.9, min(width, height) / 900.0))
    font = cv2.FONT_HERSHEY_SIMPLEX

    for det in detections:
        color = _SEVERITY_BGR.get(det.severity.lower(), (233, 165, 14))
        if det.polygon_xy and len(det.polygon_xy) >= 3:
            pts = np.array(
                [
                    [
                        int(round(max(0.0, min(float(width - 1), x)))),
                        int(round(max(0.0, min(float(height - 1), y)))),
                    ]
                    for x, y in det.polygon_xy
                ],
                dtype=np.int32,
            )
            cv2.fillPoly(overlay, [pts], color)
            cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=stroke)

        x1 = int(round(max(0.0, min(float(width - 1), det.x_min))))
        y1 = int(round(max(0.0, min(float(height - 1), det.y_min))))
        x2 = int(round(max(0.0, min(float(width - 1), det.x_max))))
        y2 = int(round(max(0.0, min(float(height - 1), det.y_max))))

        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, stroke)

        caption = f"#{det.index} {det.label} {round(det.confidence * 100):.0f}%"
        (tw, th), baseline = cv2.getTextSize(caption, font, font_scale, 1)
        pad = 4
        label_top = max(0, y1 - th - baseline - pad * 2)
        label_bottom = label_top + th + baseline + pad * 2
        label_right = min(width - 1, x1 + tw + pad * 2)
        cv2.rectangle(canvas, (x1, label_top), (label_right, label_bottom), color, -1)
        cv2.putText(
            canvas,
            caption,
            (x1 + pad, label_bottom - baseline - pad),
            font,
            font_scale,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    blended = cv2.addWeighted(overlay, mask_alpha, canvas, 1.0 - mask_alpha, 0)
    ok, encoded = cv2.imencode(".png", blended)
    if not ok:
        raise RuntimeError("OpenCV failed to encode annotated detection PNG.")
    return bytes(encoded.tobytes())
