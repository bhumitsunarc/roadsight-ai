"""Rule-based pavement repair material recommendation and layered quantity engine."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.core.constants import DEFAULT_CURRENCY, DEFAULT_TACK_COAT_RATE_KG_M2
from app.services.estimation.engine import (
    EstimationRequest,
    MaterialEstimationEngine,
    SurfaceCoatingRequest,
)
from app.services.estimation.materials import MaterialSpec, normalize_material_code

SurfaceCondition = Literal["dry", "damp", "wet", "standing_water", "unknown"]
RoadSurfaceType = Literal["asphalt", "concrete", "composite", "unpaved"]
TrafficLevel = Literal["low", "medium", "high", "highway"]
RepairUrgency = Literal["permanent", "temporary", "emergency"]
WeatherCondition = Literal["dry_warm", "cold_wet", "freezing", "unknown"]


class RecommendationPolicy(BaseModel):
    """Configurable engineering thresholds controlling repair material rules."""

    deep_pothole_base_threshold_m: float = Field(default=0.10, gt=0.02, le=1.0)
    surface_wearing_lift_m: float = Field(default=0.06, gt=0.02, le=0.25)
    min_base_layer_depth_m: float = Field(default=0.03, gt=0.01, le=0.5)
    high_traffic_pmb_depth_m: float = Field(default=0.05, gt=0.01, le=0.5)
    default_tack_coat_rate_kg_m2: float = Field(
        default=DEFAULT_TACK_COAT_RATE_KG_M2, gt=0.05, le=2.0
    )
    require_tack_coat_for_hot_asphalt: bool = True
    require_tack_coat_for_cold_mix: bool = False


class MaterialRecommendationContext(BaseModel):
    """Pothole geometry, surface, traffic, weather, and calibration context."""

    length_m: float = Field(gt=0)
    width_m: float = Field(gt=0)
    depth_m: float = Field(gt=0)
    surface_area_m2: float = Field(gt=0)
    volume_m3: float = Field(gt=0)
    surface_condition: SurfaceCondition = "unknown"
    road_surface_type: RoadSurfaceType = "asphalt"
    traffic_level: TrafficLevel = "medium"
    repair_urgency: RepairUrgency = "permanent"
    base_layer_damaged: bool = False
    weather_condition: WeatherCondition = "unknown"
    preferred_material_code: str | None = None
    available_materials: set[str] | None = None
    currency: str = DEFAULT_CURRENCY
    verification_status: Literal["estimated", "physically_verified"] = "estimated"
    calibration_reference: str | None = None
    db_specs: dict[str, MaterialSpec] = Field(default_factory=dict)


class RecommendedMaterialLineItem(BaseModel):
    """Single deterministic material quantity and cost line item."""

    material_code: str
    material_name: str
    role: Literal["primary_fill", "bonding_coat", "base_layer"]
    calculation_basis: Literal["compacted_volume", "treated_surface_area"]
    layer_thickness_m: float | None = None
    treated_area_m2: float | None = None
    application_rate_kg_m2: float | None = None
    volume_m3: float
    compacted_density_kg_m3: float
    compaction_allowance_pct: float
    wastage_allowance_pct: float
    applicable_allowance_factor: float
    base_mass_kg: float
    mass_kg: float
    mass_tonnes: float
    price_per_kg: float
    price_available: bool
    is_indicative_price: bool
    price_source: str
    estimated_cost: float
    currency: str
    formula: str
    suitability_reason: str


class MaterialRecommendationPlan(BaseModel):
    """Complete rule-based recommendation and layered deterministic material schedule."""

    recommended_method: str
    primary_material_code: str
    materials: list[RecommendedMaterialLineItem]
    excluded_materials: list[dict[str, str]]
    reasons: list[str]
    assumptions: list[str]
    total_mass_kg: float
    total_estimated_cost: float
    currency: str


class RuleBasedMaterialRecommender:
    """Deterministic civil-engineering rule engine for road repair material selection."""

    def __init__(
        self,
        *,
        policy: RecommendationPolicy | None = None,
        estimation_engine: MaterialEstimationEngine | None = None,
    ) -> None:
        self.policy = policy or RecommendationPolicy()
        self.engine = estimation_engine or MaterialEstimationEngine()

    def _is_available(self, code: str, ctx: MaterialRecommendationContext) -> bool:
        if ctx.available_materials is None:
            return True
        return normalize_material_code(code) in {
            normalize_material_code(c) for c in ctx.available_materials
        }

    def recommend_and_calculate(
        self, ctx: MaterialRecommendationContext
    ) -> MaterialRecommendationPlan:
        """Select applicable materials via rules and compute each layer/coat deterministically."""
        reasons: list[str] = []
        assumptions: list[str] = []
        excluded: list[dict[str, str]] = []
        items: list[RecommendedMaterialLineItem] = []

        wet_or_freezing = ctx.surface_condition in ("wet", "standing_water") or (
            ctx.weather_condition in ("cold_wet", "freezing")
        )
        is_emergency = ctx.repair_urgency in ("temporary", "emergency")
        preferred = (
            normalize_material_code(ctx.preferred_material_code)
            if ctx.preferred_material_code
            else None
        )

        # 1. Select Primary Surface Course Material
        if preferred and self._is_available(preferred, ctx):
            primary_code = preferred
            reasons.append(
                f"Caller explicitly selected '{preferred}' as the primary repair material."
            )
            if primary_code == "rapid_set_concrete":
                method = "Rigid Concrete Patch Repair"
            elif primary_code == "cold_mix_asphalt":
                method = "Cold-Mix Asphalt Patch"
            elif primary_code == "polymer_modified_bitumen":
                method = "Polymer-Modified Hot Asphalt Cut & Patch"
            else:
                method = "Hot-Mix Asphalt (HMA) Cut & Patch"
        elif ctx.road_surface_type == "concrete" and self._is_available("rapid_set_concrete", ctx):
            primary_code = "rapid_set_concrete"
            method = "Rigid Concrete Patch Repair"
            reasons.append(
                "Concrete pavement surface detected; rapid-set cementitious concrete patch "
                "selected for thermal and structural compatibility."
            )
        elif (
            is_emergency
            or wet_or_freezing
            or not self._is_available("hot_mix_asphalt", ctx)
        ) and self._is_available("cold_mix_asphalt", ctx):
            primary_code = "cold_mix_asphalt"
            method = (
                "Emergency Cold-Mix Fill"
                if is_emergency
                else "All-Weather Cold-Mix Fill (Wet/Cold Site Conditions)"
            )
            trigger = (
                "temporary/emergency repair urgency"
                if is_emergency
                else (
                    f"moisture/weather conditions (surface={ctx.surface_condition}, "
                    f"weather={ctx.weather_condition})"
                )
            )
            reasons.append(
                f"Cold Mix Asphalt selected due to {trigger}; "
                "hot mix requires dry substrate and full compaction."
            )
        elif (
            ctx.traffic_level in ("high", "highway")
            and ctx.depth_m >= self.policy.high_traffic_pmb_depth_m
            and self._is_available("polymer_modified_bitumen", ctx)
        ):
            primary_code = "polymer_modified_bitumen"
            method = "Polymer-Modified Hot Asphalt Structural Patch"
            reasons.append(
                f"High/highway traffic and {ctx.depth_m * 1000:.0f} mm depth exceed "
                f"{self.policy.high_traffic_pmb_depth_m * 1000:.0f} mm threshold; "
                "PMB selected for rutting resistance."
            )
        else:
            primary_code = "hot_mix_asphalt"
            method = "Permanent Hot-Mix Asphalt (HMA) Cut & Patch"
            reasons.append(
                "Hot Mix Asphalt selected for permanent repair under suitable conditions."
            )

        if ctx.surface_condition == "unknown":
            assumptions.append(
                "Surface moisture not recorded; verify cavity is dry before placing "
                "hot-mix asphalt or tack coat."
            )
        if ctx.weather_condition == "unknown":
            assumptions.append(
                "Ambient weather not recorded; verify temperature/dryness meets mix placement spec."
            )

        # 2. Decide Whether Layered Granular Base Reconstruction Is Required
        needs_base_layer = (
            (ctx.base_layer_damaged or ctx.depth_m >= self.policy.deep_pothole_base_threshold_m)
            and primary_code != "granular_base_aggregate"
            and not is_emergency
            and self._is_available("granular_base_aggregate", ctx)
        )

        surface_layer_volume = ctx.volume_m3
        surface_layer_depth = ctx.depth_m

        if needs_base_layer and ctx.depth_m > self.policy.surface_wearing_lift_m:
            surface_layer_depth = min(self.policy.surface_wearing_lift_m, ctx.depth_m * 0.6)
            base_layer_depth = max(
                ctx.depth_m - surface_layer_depth, self.policy.min_base_layer_depth_m
            )
            # Rebalance proportionally against actual total integrated/geometric volume
            total_split_depth = surface_layer_depth + base_layer_depth
            base_fraction = base_layer_depth / total_split_depth
            surface_fraction = surface_layer_depth / total_split_depth

            base_layer_volume = ctx.volume_m3 * base_fraction
            surface_layer_volume = ctx.volume_m3 * surface_fraction

            base_spec = ctx.db_specs.get("granular_base_aggregate")
            # Scale rectangular equivalent depth to match exact split volume cleanly
            base_calc = self.engine.calculate(
                EstimationRequest(
                    length=ctx.surface_area_m2,
                    width=1.0,
                    depth=base_layer_volume / ctx.surface_area_m2,
                    shape_mode="rectangular",
                    material_code="granular_base_aggregate",
                    currency=ctx.currency,
                    measurement_verification_status=ctx.verification_status,
                    calibration_reference=ctx.calibration_reference,
                    db_material_override=base_spec,
                )
            )
            base_reason = (
                "base damage reported"
                if ctx.base_layer_damaged
                else (
                    f"cavity depth {ctx.depth_m * 1000:.0f} mm >= "
                    f"{self.policy.deep_pothole_base_threshold_m * 1000:.0f} mm"
                )
            )
            items.append(
                RecommendedMaterialLineItem(
                    material_code=base_calc.material_code,
                    material_name=base_calc.material_name,
                    role="base_layer",
                    calculation_basis="compacted_volume",
                    layer_thickness_m=round(base_layer_depth, 4),
                    volume_m3=base_calc.volume_m3,
                    compacted_density_kg_m3=base_calc.compacted_density_kg_m3,
                    compaction_allowance_pct=base_calc.compaction_allowance_pct,
                    wastage_allowance_pct=base_calc.wastage_allowance_pct,
                    applicable_allowance_factor=base_calc.applicable_allowance_factor,
                    base_mass_kg=base_calc.base_mass_kg,
                    mass_kg=base_calc.mass_kg,
                    mass_tonnes=base_calc.mass_tonnes,
                    price_per_kg=base_calc.price_per_kg,
                    price_available=base_calc.price_available,
                    is_indicative_price=base_calc.is_indicative_price,
                    price_source=base_calc.price_source,
                    estimated_cost=base_calc.estimated_cost,
                    currency=base_calc.currency,
                    formula=base_calc.formula_summary["mass"],
                    suitability_reason=f"Base layer reconstruction required ({base_reason}).",
                )
            )
            method = f"Two-Layer Structural Repair (Base Aggregate + {method})"
            reasons.append(
                f"Layered volume split: {base_fraction * 100:.0f}% Granular Base Aggregate lift "
                f"+ {surface_fraction * 100:.0f}% {primary_code} wearing course."
            )
        else:
            excluded.append(
                {
                    "material_code": "granular_base_aggregate",
                    "reason": (
                        "Not required: no structural base failure reported and depth is "
                        "within single-course limit."
                    ),
                }
            )

        # 3. Primary Surface Wearing Course Calculation (using exact surface_layer_volume)
        primary_spec = ctx.db_specs.get(primary_code)
        equiv_depth_m = surface_layer_volume / ctx.surface_area_m2
        primary_calc = self.engine.calculate(
            EstimationRequest(
                length=ctx.surface_area_m2,
                width=1.0,
                depth=equiv_depth_m,
                shape_mode="rectangular",
                material_code=primary_code,
                currency=ctx.currency,
                measurement_verification_status=ctx.verification_status,
                calibration_reference=ctx.calibration_reference,
                db_material_override=primary_spec,
            )
        )
        items.insert(
            0,
            RecommendedMaterialLineItem(
                material_code=primary_calc.material_code,
                material_name=primary_calc.material_name,
                role="primary_fill",
                calculation_basis="compacted_volume",
                layer_thickness_m=round(surface_layer_depth, 4),
                volume_m3=primary_calc.volume_m3,
                compacted_density_kg_m3=primary_calc.compacted_density_kg_m3,
                compaction_allowance_pct=primary_calc.compaction_allowance_pct,
                wastage_allowance_pct=primary_calc.wastage_allowance_pct,
                applicable_allowance_factor=primary_calc.applicable_allowance_factor,
                base_mass_kg=primary_calc.base_mass_kg,
                mass_kg=primary_calc.mass_kg,
                mass_tonnes=primary_calc.mass_tonnes,
                price_per_kg=primary_calc.price_per_kg,
                price_available=primary_calc.price_available,
                is_indicative_price=primary_calc.is_indicative_price,
                price_source=primary_calc.price_source,
                estimated_cost=primary_calc.estimated_cost,
                currency=primary_calc.currency,
                formula=primary_calc.formula_summary["mass"],
                suitability_reason=reasons[0],
            ),
        )

        # 4. Tack Coat Only When Required by Asphalt Repair Method & Dry/Suitable Bonding
        needs_tack_coat = (
            primary_code in ("hot_mix_asphalt", "polymer_modified_bitumen")
            and self.policy.require_tack_coat_for_hot_asphalt
            and not wet_or_freezing
            and self._is_available("bitumen_tack_coat", ctx)
        ) or (
            primary_code == "cold_mix_asphalt"
            and self.policy.require_tack_coat_for_cold_mix
            and not is_emergency
            and not wet_or_freezing
            and self._is_available("bitumen_tack_coat", ctx)
        )

        if needs_tack_coat:
            tack_spec = ctx.db_specs.get("bitumen_tack_coat")
            tack_calc = self.engine.calculate_surface_coating(
                SurfaceCoatingRequest(
                    treated_surface_area_m2=ctx.surface_area_m2,
                    material_code="bitumen_tack_coat",
                    application_rate_kg_m2=self.policy.default_tack_coat_rate_kg_m2,
                    currency=ctx.currency,
                    db_material_override=tack_spec,
                )
            )
            items.append(
                RecommendedMaterialLineItem(
                    material_code=tack_calc.material_code,
                    material_name=tack_calc.material_name,
                    role="bonding_coat",
                    calculation_basis="treated_surface_area",
                    treated_area_m2=tack_calc.treated_surface_area_m2,
                    application_rate_kg_m2=tack_calc.application_rate_kg_m2,
                    volume_m3=0.0,
                    compacted_density_kg_m3=1020.0,
                    compaction_allowance_pct=0.0,
                    wastage_allowance_pct=tack_calc.wastage_allowance_pct,
                    applicable_allowance_factor=tack_calc.applicable_allowance_factor,
                    base_mass_kg=tack_calc.base_mass_kg,
                    mass_kg=tack_calc.mass_kg,
                    mass_tonnes=tack_calc.mass_tonnes,
                    price_per_kg=tack_calc.price_per_kg,
                    price_available=tack_calc.price_available,
                    is_indicative_price=tack_calc.is_indicative_price,
                    price_source=tack_calc.price_source,
                    estimated_cost=tack_calc.estimated_cost,
                    currency=tack_calc.currency,
                    formula=tack_calc.formula,
                    suitability_reason=(
                        f"Applied to {ctx.surface_area_m2:.3f} m2 milled asphalt bond surface at "
                        f"{tack_calc.application_rate_kg_m2:.2f} kg/m2 rate."
                    ),
                )
            )
            reasons.append(
                f"Bitumen Tack Coat Emulsion calculated from treated surface area "
                f"({ctx.surface_area_m2:.3f} m2) at configured rate "
                f"{tack_calc.application_rate_kg_m2:.2f} kg/m2."
            )
        else:
            skip_reason = (
                "Not required for cementitious concrete repair."
                if primary_code == "rapid_set_concrete"
                else "Skipped for temporary/emergency or wet/cold cold-mix patch."
            )
            excluded.append({"material_code": "bitumen_tack_coat", "reason": skip_reason})

        total_mass_kg = round(sum(item.mass_kg for item in items), 3)
        total_cost = round(sum(item.estimated_cost for item in items), 2)

        return MaterialRecommendationPlan(
            recommended_method=method,
            primary_material_code=primary_code,
            materials=items,
            excluded_materials=excluded,
            reasons=reasons,
            assumptions=assumptions,
            total_mass_kg=total_mass_kg,
            total_estimated_cost=total_cost,
            currency=ctx.currency,
        )
