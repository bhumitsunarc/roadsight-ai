"""Deterministic material estimation service exports."""

from app.services.estimation.depth_integration import (
    DepthIntegrationError,
    DepthIntegrationResult,
    integrate_depth_grid,
)
from app.services.estimation.engine import (
    EstimationRequest,
    EstimationResult,
    EstimationValidationError,
    MaterialEstimationEngine,
    NormalizedDimensionsM,
    ShapeMode,
    VerificationStatus,
)
from app.services.estimation.materials import (
    MATERIAL_CODE_ALIASES,
    MaterialSpec,
    UnknownMaterialError,
    get_material_preset,
    list_material_presets,
    normalize_material_code,
    resolve_material_spec,
)
from app.services.estimation.units import (
    DensityUnit,
    LengthUnit,
    PriceUnit,
    UnitConversionError,
    convert_density_to_kg_m3,
    convert_length_to_meters,
    convert_price_to_per_kg,
)

__all__ = [
    "MATERIAL_CODE_ALIASES",
    "DensityUnit",
    "DepthIntegrationError",
    "DepthIntegrationResult",
    "EstimationRequest",
    "EstimationResult",
    "EstimationValidationError",
    "LengthUnit",
    "MaterialEstimationEngine",
    "MaterialSpec",
    "NormalizedDimensionsM",
    "PriceUnit",
    "ShapeMode",
    "UnitConversionError",
    "UnknownMaterialError",
    "VerificationStatus",
    "convert_density_to_kg_m3",
    "convert_length_to_meters",
    "convert_price_to_per_kg",
    "get_material_preset",
    "integrate_depth_grid",
    "list_material_presets",
    "normalize_material_code",
    "resolve_material_spec",
]
