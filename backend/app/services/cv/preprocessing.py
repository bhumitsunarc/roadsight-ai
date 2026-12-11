"""Road image decoding, EXIF orientation normalization, and contrast preprocessing."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import BadRequestError


@dataclass(slots=True)
class PreprocessedRoadImage:
    """Normalized RGB/BGR image buffers and metadata prepared for YOLO inference."""

    original_rgb: Any
    inference_bgr: Any
    width_px: int
    height_px: int
    mean_luma: float = 128.0
    orientation_corrected: bool = False
    exif_metadata: dict[str, Any] = field(default_factory=dict)


def _extract_safe_exif(img: Any) -> dict[str, Any]:
    """Extract JSON-safe basic camera/timestamp EXIF fields without binary blobs."""
    from PIL import ExifTags

    safe: dict[str, Any] = {}
    try:
        raw_exif = img.getexif()
    except Exception:
        return safe
    if not raw_exif:
        return safe

    allowed_tags = {
        "Make",
        "Model",
        "Software",
        "DateTime",
        "DateTimeOriginal",
        "Orientation",
        "FocalLength",
        "FocalLengthIn35mmFilm",
    }
    for tag_id, value in raw_exif.items():
        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
        if tag_name not in allowed_tags:
            continue
        if isinstance(value, (int, float, str, bool)):
            safe[tag_name] = value
        elif hasattr(value, "numerator") and hasattr(value, "denominator"):
            denom = getattr(value, "denominator", 1) or 1
            safe[tag_name] = round(float(value.numerator) / float(denom), 4)
        else:
            safe[tag_name] = str(value)[:120]
    return safe


def preprocess_road_image(
    image_bytes: bytes,
    *,
    apply_clahe: bool = False,
) -> PreprocessedRoadImage:
    """Decode road image bytes, normalize EXIF orientation, and build inference buffer.

    Preserves raw EXIF-corrected colors by default so sunlit/wet water-filled potholes
    retain natural boundary contrast; ``apply_clahe=True`` enables LAB contrast
    normalization for dark shadowed road frames.
    """
    if not image_bytes:
        raise BadRequestError("Image payload is empty; cannot preprocess for detection.")

    import cv2
    import numpy as np
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(image_bytes)) as pil_img:
            exif_meta = _extract_safe_exif(pil_img)
            raw_orientation = exif_meta.get("Orientation", 1)
            normalized_img = ImageOps.exif_transpose(pil_img).convert("RGB")
            width_px, height_px = normalized_img.size
            if width_px < 16 or height_px < 16:
                raise BadRequestError(
                    f"Image resolution ({width_px}x{height_px}) is too small for pothole detection."
                )
            original_rgb = np.asarray(normalized_img, dtype=np.uint8)
    except BadRequestError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise BadRequestError(
            "Unable to decode uploaded image for computer vision preprocessing.",
            details={"reason": str(exc)},
        ) from exc

    inference_bgr = cv2.cvtColor(original_rgb, cv2.COLOR_RGB2BGR)
    mean_luma = float(cv2.cvtColor(inference_bgr, cv2.COLOR_BGR2GRAY).mean())
    if apply_clahe:
        lab = cv2.cvtColor(inference_bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l_ch)
        merged = cv2.merge((l_enhanced, a_ch, b_ch))
        inference_bgr = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    return PreprocessedRoadImage(
        original_rgb=original_rgb,
        inference_bgr=inference_bgr,
        width_px=width_px,
        height_px=height_px,
        mean_luma=mean_luma,
        orientation_corrected=bool(raw_orientation and raw_orientation != 1),
        exif_metadata=exif_meta,
    )
