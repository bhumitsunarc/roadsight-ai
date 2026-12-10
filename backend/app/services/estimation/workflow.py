"""Shared deterministic measurement, geometry volume, and rule-based material workflow."""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.core.constants import DEFAULT_CURRENCY
from app.services.estimation.engine import (
    EstimationRequest,
    MaterialEstimationEngine,
    ShapeMode,
    VerificationStatus,
)
from app.services.estimation.materials import MaterialSpec
from app.services.estimation.recommender import (
    MaterialRecommendationContext,
    MaterialRecommendationPlan,
    RepairUrgency,
    RoadSurfaceType,
    RuleBasedMaterialRecommender,
    SurfaceCondition,
    TrafficLevel,
    WeatherCondition,
)


@dataclass(slots=True)
class MeasurementAndPlanBundle:
    """Unified output of deterministic geometry calculation and rule-based recommendation."""

    length_m: float
    width_m: float
    depth_m: float
    surface_area_m2: float
    volume_m3: float
    shape_mode: ShapeMode
    volume_formula: str
    measurement_source: str
    verification_status: VerificationStatus
    calibration_status: str
    calibration_method: str | None
    calibration_reference: str | None
    reference_object_label: str | None
    is_manually_verified: bool
    measurement_confidence: float
    warnings: list[str]
    assumptions: list[str]
    plan: MaterialRecommendationPlan


def evaluate_measurement_and_materials(
    *,
    length_m: float,
    width_m: float,
    depth_m: float,
    shape_mode: ShapeMode,
    measurement_source: str,
    verification_status: VerificationStatus,
    calibration_status: str,
    calibration_method: str | None = None,
    calibration_reference: str | None = None,
    reference_object_label: str | None = None,
    is_manually_verified: bool = False,
    measurement_confidence: float = 0.4,
    surface_condition: SurfaceCondition = "unknown",
    road_surface_type: RoadSurfaceType = "asphalt",
    traffic_level: TrafficLevel = "medium",
    repair_urgency: RepairUrgency = "permanent",
    base_layer_damaged: bool = False,
    weather_condition: WeatherCondition = "unknown",
    preferred_material_code: str | None = None,
    currency: str = DEFAULT_CURRENCY,
    db_specs: dict[str, MaterialSpec] | None = None,
    estimation_engine: MaterialEstimationEngine | None = None,
) -> MeasurementAndPlanBundle:
    """Compute geometry volume deterministically and generate rule-based repair schedule."""
    engine = estimation_engine or MaterialEstimationEngine()
    recommender = RuleBasedMaterialRecommender(estimation_engine=engine)

    # 1. Deterministic Geometry Volume Calculation
    # Compute base geometry using a temporary material calculation on the selected shape mode.
    geo_calc = engine.calculate(
        EstimationRequest(
            length=length_m,
            width=width_m,
            depth=depth_m,
            dimension_unit="m",
            shape_mode=shape_mode,
            material_code="hot_mix_asphalt",
            measurement_verification_status=verification_status,
            calibration_reference=calibration_reference,
            measurement_source=measurement_source,
            db_material_override=(db_specs or {}).get("hot_mix_asphalt"),
        )
    )

    norm_len = geo_calc.normalized_dimensions_m.length_m
    norm_wid = geo_calc.normalized_dimensions_m.width_m
    norm_dep = geo_calc.normalized_dimensions_m.depth_m
    surface_area_m2 = geo_calc.surface_area_m2
    volume_m3 = geo_calc.volume_m3
    volume_formula = geo_calc.formula_summary["volume"]

    # 2. Honest Provenance Warnings & Confidence Checks
    warnings: list[str] = []
    assumptions: list[str] = []
    capped_confidence = max(0.0, min(1.0, float(measurement_confidence)))

    if calibration_status == "uncalibrated" or measurement_source == "ai_uncalibrated_rgb":
        capped_confidence = min(capped_confidence, 0.45)
        warnings.append(
            "Uncalibrated single RGB image: length, width, and depth are approximate visual "
            "estimates, not physical measurements. Verify on-site with a tape measure or "
            "known-size reference object before procuring material."
        )
    elif measurement_source == "reference_scale" and verification_status != "physically_verified":
        capped_confidence = min(capped_confidence, 0.72)
        warnings.append(
            "Horizontal span is calibrated from reference scale, while depth remains visually "
            "estimated. Confirm depth on-site before material dispatch."
        )

    if norm_dep > max(norm_len, norm_wid) * 1.5:
        warnings.append(
            f"Unusual aspect ratio: depth ({norm_dep:.3f} m) exceeds 1.5x horizontal span "
            f"({max(norm_len, norm_wid):.3f} m). Double-check measurements."
        )

    if shape_mode == "bowl_paraboloid":
        assumptions.append(
            "Natural cavity modeled as a tapered parabolic bowl "
            "(Volume = 0.5 * (pi/4) * Length * Width * MaxDepth)."
        )
    elif shape_mode == "elliptical":
        assumptions.append(
            "Cavity modeled as an elliptical cut with uniform average depth "
            "(Volume = (pi/4) * Length * Width * AvgDepth)."
        )
    else:
        assumptions.append(
            "Cavity modeled as a rectangular saw-cut prism (Volume = Length * Width * AvgDepth)."
        )

    # 3. Rule-Based Material Selection & Layered Calculation
    plan = recommender.recommend_and_calculate(
        MaterialRecommendationContext(
            length_m=norm_len,
            width_m=norm_wid,
            depth_m=norm_dep,
            surface_area_m2=surface_area_m2,
            volume_m3=volume_m3,
            surface_condition=surface_condition,
            road_surface_type=road_surface_type,
            traffic_level=traffic_level,
            repair_urgency=repair_urgency,
            base_layer_damaged=base_layer_damaged,
            weather_condition=weather_condition,
            preferred_material_code=preferred_material_code,
            currency=currency,
            verification_status=verification_status,
            calibration_reference=calibration_reference,
            db_specs=db_specs or {},
        )
    )
    assumptions.extend(plan.assumptions)

    # Verify volume/mass sanity
    if not math.isfinite(volume_m3) or volume_m3 <= 0:
        raise ValueError("Computed cavity volume must be finite and greater than zero.")

    return MeasurementAndPlanBundle(
        length_m=norm_len,
        width_m=norm_wid,
        depth_m=norm_dep,
        surface_area_m2=surface_area_m2,
        volume_m3=volume_m3,
        shape_mode=shape_mode,
        volume_formula=volume_formula,
        measurement_source=measurement_source,
        verification_status=verification_status,
        calibration_status=calibration_status,
        calibration_method=calibration_method,
        calibration_reference=calibration_reference,
        reference_object_label=reference_object_label,
        is_manually_verified=is_manually_verified,
        measurement_confidence=round(capped_confidence, 2),
        warnings=warnings,
        assumptions=assumptions,
        plan=plan,
    )
