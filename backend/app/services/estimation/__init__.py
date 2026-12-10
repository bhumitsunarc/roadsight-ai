"""Deterministic road repair material estimation and recommendation services."""

from app.services.estimation.depth_integration import (
    CrossSectionIntegrationResult,
    DepthIntegrationError,
    DepthIntegrationResult,
    integrate_cross_sections,
    integrate_depth_grid,
)
from app.services.estimation.engine import (
    EstimationRequest,
    EstimationResult,
    EstimationValidationError,
    MaterialEstimationEngine,
    NormalizedDimensionsM,
    ShapeMode,
    SurfaceCoatingRequest,
    SurfaceCoatingResult,
    VerificationStatus,
)
from app.services.estimation.materials import (
    MaterialSpec,
    UnknownMaterialError,
    get_material_preset,
    list_material_presets,
    normalize_material_code,
    resolve_material_spec,
)
from app.services.estimation.recommender import (
    MaterialRecommendationContext,
    MaterialRecommendationPlan,
    RecommendationPolicy,
    RecommendedMaterialLineItem,
    RuleBasedMaterialRecommender,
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
    "CrossSectionIntegrationResult",
    "DensityUnit",
    "DepthIntegrationError",
    "DepthIntegrationResult",
    "EstimationRequest",
    "EstimationResult",
    "EstimationValidationError",
    "LengthUnit",
    "MaterialEstimationEngine",
    "MaterialRecommendationContext",
    "MaterialRecommendationPlan",
    "MaterialSpec",
    "NormalizedDimensionsM",
    "PriceUnit",
    "RecommendationPolicy",
    "RecommendedMaterialLineItem",
    "RuleBasedMaterialRecommender",
    "ShapeMode",
    "SurfaceCoatingRequest",
    "SurfaceCoatingResult",
    "UnitConversionError",
    "UnknownMaterialError",
    "VerificationStatus",
    "convert_density_to_kg_m3",
    "convert_length_to_meters",
    "convert_price_to_per_kg",
    "get_material_preset",
    "integrate_cross_sections",
    "integrate_depth_grid",
    "list_material_presets",
    "normalize_material_code",
    "resolve_material_spec",
]
