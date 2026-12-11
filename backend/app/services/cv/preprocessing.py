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


def _rational_to_float(val: Any) -> float | None:
    """Convert PIL IFDRational or (numerator, denominator) tuple to float safely."""
    try:
        if hasattr(val, "numerator") and hasattr(val, "denominator"):
            denom = float(getattr(val, "denominator", 1) or 1)
            return float(val.numerator) / denom if denom != 0 else None
        if isinstance(val, (tuple, list)) and len(val) == 2:
            denom = float(val[1])
            return float(val[0]) / denom if denom != 0 else None
        return float(val)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _dms_to_decimal(dms_values: Any, ref: Any) -> float | None:
    """Convert EXIF GPS DMS (deg, min, sec) sequence + N/S/E/W ref to decimal degrees."""
    if not isinstance(dms_values, (tuple, list)) or len(dms_values) != 3:
        return None
    deg = _rational_to_float(dms_values[0])
    minutes = _rational_to_float(dms_values[1])
    seconds = _rational_to_float(dms_values[2])
    if deg is None or minutes is None or seconds is None:
        return None
    decimal = abs(deg) + abs(minutes) / 60.0 + abs(seconds) / 3600.0
    ref_str = str(ref or "").strip().upper()
    if ref_str in {"S", "W"}:
        decimal = -decimal
    return round(decimal, 7)


def _extract_safe_exif(img: Any) -> dict[str, Any]:
    """Extract JSON-safe camera, timestamp, and GPS EXIF fields without binary blobs."""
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

    # Parse EXIF GPS IFD (tag 0x8825 = 34853) when present
    try:
        gps_ifd = raw_exif.get_ifd(0x8825)
    except Exception:
        gps_ifd = None

    if isinstance(gps_ifd, dict) and gps_ifd:
        gps_named: dict[str, Any] = {
            ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()
        }
        lat = _dms_to_decimal(gps_named.get("GPSLatitude"), gps_named.get("GPSLatitudeRef"))
        lng = _dms_to_decimal(gps_named.get("GPSLongitude"), gps_named.get("GPSLongitudeRef"))
        if (
            lat is not None
            and lng is not None
            and -90.0 <= lat <= 90.0
            and -180.0 <= lng <= 180.0
            and not (lat == 0.0 and lng == 0.0)
        ):
            safe["gps_latitude"] = lat
            safe["gps_longitude"] = lng
            if "GPSAltitude" in gps_named:
                alt = _rational_to_float(gps_named["GPSAltitude"])
                if alt is not None:
                    alt_ref = gps_named.get("GPSAltitudeRef")
                    if alt_ref in (1, b"\x01"):
                        alt = -alt
                    safe["gps_altitude_m"] = round(alt, 2)
            # EXIF tag GPSHPositioningError (31) gives horizontal uncertainty in meters
            acc_m = _rational_to_float(gps_named.get("GPSHPositioningError"))
            if acc_m is None and "GPSDOP" in gps_named:
                dop = _rational_to_float(gps_named["GPSDOP"])
                if dop is not None and dop > 0:
                    acc_m = round(dop * 5.0, 2)
            if acc_m is not None and acc_m >= 0:
                safe["gps_accuracy_m"] = round(acc_m, 2)
            if "GPSDateStamp" in gps_named:
                safe["gps_datestamp"] = str(gps_named["GPSDateStamp"])[:32]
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
