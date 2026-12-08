"""Shared constants for media uploads, domain enums, unit conversion, and material presets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# ---------------------------------------------------------------------------
# Upload & Media Validation Constants
# ---------------------------------------------------------------------------

UPLOAD_STREAM_CHUNK_BYTES: Final[int] = 1024 * 1024  # 1 MiB chunked read
DEFAULT_MAX_UPLOAD_MB: Final[int] = 50

ALLOWED_IMAGE_MIME_TYPES: Final[dict[str, str]] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

ALLOWED_VIDEO_MIME_TYPES: Final[dict[str, str]] = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
}

ALLOWED_MEDIA_MIME_TYPES: Final[dict[str, str]] = {
    **ALLOWED_IMAGE_MIME_TYPES,
    **ALLOWED_VIDEO_MIME_TYPES,
}

ALLOWED_IMAGE_EXTENSIONS: Final[frozenset[str]] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ALLOWED_VIDEO_EXTENSIONS: Final[frozenset[str]] = frozenset({".mp4", ".mov", ".webm"})
ALLOWED_MEDIA_EXTENSIONS: Final[frozenset[str]] = (
    ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS
)

EXTENSION_TO_CANONICAL_MIME: Final[dict[str, str]] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
}

# ---------------------------------------------------------------------------
# Domain Status & Source Vocabularies
# ---------------------------------------------------------------------------

INSPECTION_STATUSES: Final[tuple[str, ...]] = (
    "pending",
    "uploaded",
    "processing",
    "completed",
    "failed",
)

CAPTURE_SOURCES: Final[tuple[str, ...]] = (
    "dashcam",
    "drone",
    "mobile",
    "manual_upload",
)

SEVERITY_LEVELS: Final[tuple[str, ...]] = (
    "low",
    "medium",
    "high",
    "critical",
)

VERIFICATION_STATUSES: Final[tuple[str, ...]] = (
    "estimated",
    "physically_verified",
)

CALIBRATION_STATUSES: Final[tuple[str, ...]] = (
    "uncalibrated",
    "calibrated",
)

# ---------------------------------------------------------------------------
# Deterministic Unit Conversion Factors
# ---------------------------------------------------------------------------

LENGTH_TO_METERS: Final[dict[str, float]] = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "in": 0.0254,
    "ft": 0.3048,
}

DENSITY_TO_KG_PER_M3: Final[dict[str, float]] = {
    "kg/m3": 1.0,
    "g/cm3": 1000.0,
    "t/m3": 1000.0,
    "lb/ft3": 16.01846337396,
}

PRICE_TO_PER_KG: Final[dict[str, float]] = {
    "per_kg": 1.0,
    "per_tonne": 0.001,
    "per_lb": 2.20462262185,
}

# ---------------------------------------------------------------------------
# Material & Allowance Constants (Reference Defaults)
# ---------------------------------------------------------------------------

DEFAULT_COMPACTION_ALLOWANCE_PCT: Final[float] = 10.0
DEFAULT_WASTAGE_ALLOWANCE_PCT: Final[float] = 5.0
MIN_ALLOWANCE_PCT: Final[float] = 0.0
MAX_ALLOWANCE_PCT: Final[float] = 100.0
DEFAULT_CURRENCY: Final[str] = "USD"


@dataclass(frozen=True, slots=True)
class MaterialPresetConstant:
    """Immutable reference specification for road repair materials."""

    code: str
    name: str
    category: str
    compacted_density_kg_m3: float
    default_price_per_kg: float
    default_compaction_allowance_pct: float
    default_wastage_allowance_pct: float
    specifications: str


MATERIAL_PRESETS: Final[dict[str, MaterialPresetConstant]] = {
    "hot_mix_asphalt": MaterialPresetConstant(
        code="hot_mix_asphalt",
        name="Hot Mix Asphalt (HMA)",
        category="asphalt",
        compacted_density_kg_m3=2350.0,
        default_price_per_kg=0.14,
        default_compaction_allowance_pct=10.0,
        default_wastage_allowance_pct=5.0,
        specifications=(
            "Dense-graded hot mix asphalt reference default for permanent pothole patching."
        ),
    ),
    "cold_mix_asphalt": MaterialPresetConstant(
        code="cold_mix_asphalt",
        name="Cold Mix Asphalt",
        category="asphalt",
        compacted_density_kg_m3=2150.0,
        default_price_per_kg=0.22,
        default_compaction_allowance_pct=8.0,
        default_wastage_allowance_pct=5.0,
        specifications=(
            "All-weather cold-patch asphalt reference default for rapid emergency fills."
        ),
    ),
    "polymer_modified_bitumen": MaterialPresetConstant(
        code="polymer_modified_bitumen",
        name="Polymer Modified Bitumen (PMB)",
        category="bitumen",
        compacted_density_kg_m3=2400.0,
        default_price_per_kg=0.28,
        default_compaction_allowance_pct=10.0,
        default_wastage_allowance_pct=5.0,
        specifications="High-rutting-resistance polymer-modified mix for heavy arterial corridors.",
    ),
    "rapid_set_concrete": MaterialPresetConstant(
        code="rapid_set_concrete",
        name="Rapid-Set Concrete Patch",
        category="concrete",
        compacted_density_kg_m3=2280.0,
        default_price_per_kg=0.32,
        default_compaction_allowance_pct=5.0,
        default_wastage_allowance_pct=5.0,
        specifications="Fast-curing Portland cement concrete patch for rigid pavement repairs.",
    ),
    "bitumen_tack_coat": MaterialPresetConstant(
        code="bitumen_tack_coat",
        name="Bitumen Tack Coat Emulsion",
        category="emulsion",
        compacted_density_kg_m3=1020.0,
        default_price_per_kg=0.95,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=8.0,
        specifications=(
            "Bonding tack-coat emulsion applied to milled edges prior to asphalt placement."
        ),
    ),
}
