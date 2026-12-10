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

DEFAULT_COMPACTION_ALLOWANCE_PCT: Final[float] = 0.0
DEFAULT_WASTAGE_ALLOWANCE_PCT: Final[float] = 5.0
DEFAULT_TACK_COAT_RATE_KG_M2: Final[float] = 0.35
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
    material_type: str = "standard"
    loose_density_kg_m3: float | None = None
    application_rate_kg_m2: float | None = None
    specification_reference: str = ""


MATERIAL_PRESETS: Final[dict[str, MaterialPresetConstant]] = {
    "hot_mix_asphalt": MaterialPresetConstant(
        code="hot_mix_asphalt",
        name="Hot Mix Asphalt (HMA)",
        category="asphalt",
        material_type="dense_graded_hma",
        compacted_density_kg_m3=2400.0,
        loose_density_kg_m3=1920.0,
        default_price_per_kg=0.14,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="ASTM D3515 / Standard Dense-Graded HMA (Indicative Default)",
        specifications=(
            "Dense-graded hot mix asphalt for permanent dry-condition pothole patching. "
            "Compacted density 2400 kg/m3 already reflects finished in-place compaction."
        ),
    ),
    "cold_mix_asphalt": MaterialPresetConstant(
        code="cold_mix_asphalt",
        name="Cold Mix Asphalt",
        category="asphalt",
        material_type="all_weather_cold_mix",
        compacted_density_kg_m3=2150.0,
        loose_density_kg_m3=1750.0,
        default_price_per_kg=0.22,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="All-Weather Cold Patch Specification (Indicative Default)",
        specifications=(
            "All-weather cold-patch asphalt for temporary, emergency, wet, or cold-weather fills."
        ),
    ),
    "polymer_modified_bitumen": MaterialPresetConstant(
        code="polymer_modified_bitumen",
        name="Polymer Modified Bitumen (PMB)",
        category="bitumen",
        material_type="polymer_modified_asphalt",
        compacted_density_kg_m3=2420.0,
        loose_density_kg_m3=1950.0,
        default_price_per_kg=0.28,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="Heavy Arterial PMB Specification (Indicative Default)",
        specifications=(
            "High-rutting-resistance polymer-modified asphalt mix for high-traffic corridors."
        ),
    ),
    "rapid_set_concrete": MaterialPresetConstant(
        code="rapid_set_concrete",
        name="Rapid-Set Concrete Patch",
        category="concrete",
        material_type="rapid_set_cement_concrete",
        compacted_density_kg_m3=2280.0,
        loose_density_kg_m3=None,
        default_price_per_kg=0.32,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="ASTM C928 Rapid-Set Concrete Patch (Indicative Default)",
        specifications="Fast-curing cementitious patch for rigid concrete pavement repairs.",
    ),
    "bitumen_tack_coat": MaterialPresetConstant(
        code="bitumen_tack_coat",
        name="Bitumen Tack Coat Emulsion",
        category="emulsion",
        material_type="cationic_emulsion",
        compacted_density_kg_m3=1020.0,
        loose_density_kg_m3=None,
        application_rate_kg_m2=0.35,
        default_price_per_kg=0.95,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="ASTM D977 / 0.35 kg/m2 Surface Rate (Indicative Default)",
        specifications=(
            "Bonding tack-coat emulsion applied by treated surface area (kg/m2) "
            "before hot-mix placement."
        ),
    ),
    "granular_base_aggregate": MaterialPresetConstant(
        code="granular_base_aggregate",
        name="Granular Base Aggregate (Crushed Stone)",
        category="base_aggregate",
        material_type="crushed_aggregate_base",
        compacted_density_kg_m3=2100.0,
        loose_density_kg_m3=1680.0,
        default_price_per_kg=0.04,
        default_compaction_allowance_pct=0.0,
        default_wastage_allowance_pct=5.0,
        specification_reference="AASHTO M147 Aggregate Base Course (Indicative Default)",
        specifications=(
            "Compacted crushed aggregate base material used when base-layer damage "
            "or deep reconstruction is required."
        ),
    ),
}
