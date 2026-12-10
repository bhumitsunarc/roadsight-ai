"""Deterministic Python material estimation engine (zero LLM involvement)."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.constants import (
    DEFAULT_CURRENCY,
    MAX_ALLOWANCE_PCT,
    MIN_ALLOWANCE_PCT,
)
from app.core.exceptions import ValidationAppError
from app.services.estimation.depth_integration import (
    CrossSectionIntegrationResult,
    DepthIntegrationError,
    DepthIntegrationResult,
    integrate_cross_sections,
    integrate_depth_grid,
)
from app.services.estimation.materials import MaterialSpec, resolve_material_spec
from app.services.estimation.units import (
    DensityUnit,
    LengthUnit,
    PriceUnit,
    UnitConversionError,
    convert_length_to_meters,
)

ShapeMode = Literal[
    "rectangular",
    "elliptical",
    "bowl_paraboloid",
    "cross_section",
    "pixel_depth_grid",
]
VerificationStatus = Literal["estimated", "physically_verified"]

MAX_POTHOLE_LENGTH_M = 50.0
MAX_POTHOLE_WIDTH_M = 25.0
MAX_POTHOLE_DEPTH_M = 2.0


class EstimationValidationError(ValidationAppError, ValueError):
    """Raised when estimation inputs violate physical or mathematical invariants."""


class EstimationRequest(BaseModel):
    """Input DTO for deterministic road repair material estimation."""

    length: float | None = Field(default=None, gt=0)
    width: float | None = Field(default=None, gt=0)
    depth: float | None = Field(default=None, gt=0)
    dimension_unit: LengthUnit = "m"
    length_unit: LengthUnit | None = None
    width_unit: LengthUnit | None = None
    depth_unit: LengthUnit | None = None
    shape_mode: ShapeMode = "rectangular"
    depth_grid_m: list[list[float]] | None = None
    mask_grid: list[list[bool]] | None = None
    pixel_gsd_mm: float | None = Field(default=None, gt=0)
    station_positions_m: list[float] | None = None
    station_widths_m: list[float] | None = None
    station_depths_m: list[float] | None = None
    material_code: str = "hot_mix_asphalt"
    compacted_density: float | None = Field(default=None, gt=0)
    density_unit: DensityUnit = "kg/m3"
    material_price: float | None = Field(default=None, ge=0)
    price_unit: PriceUnit = "per_kg"
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)
    compaction_allowance_pct: float | None = Field(
        default=None, ge=MIN_ALLOWANCE_PCT, le=MAX_ALLOWANCE_PCT
    )
    wastage_allowance_pct: float | None = Field(
        default=None, ge=MIN_ALLOWANCE_PCT, le=MAX_ALLOWANCE_PCT
    )
    measurement_verification_status: VerificationStatus = "estimated"
    calibration_reference: str | None = None
    measurement_source: str = "manual"
    measurement_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    db_material_override: MaterialSpec | None = None

    @model_validator(mode="after")
    def _validate_shape_inputs(self) -> EstimationRequest:
        if self.shape_mode == "pixel_depth_grid":
            if self.depth_grid_m is None or self.pixel_gsd_mm is None:
                raise ValueError(
                    "depth_grid_m and pixel_gsd_mm are required when shape_mode='pixel_depth_grid'."
                )
        elif self.shape_mode == "cross_section":
            if (
                not self.station_positions_m
                or not self.station_widths_m
                or not self.station_depths_m
            ):
                raise ValueError(
                    "station_positions_m, station_widths_m, and station_depths_m are required "
                    "when shape_mode='cross_section'."
                )
        else:
            missing = [
                axis
                for axis, val in (
                    ("length", self.length),
                    ("width", self.width),
                    ("depth", self.depth),
                )
                if val is None
            ]
            if missing:
                raise ValueError(
                    f"Missing required dimension(s) for shape_mode='{self.shape_mode}': "
                    f"{', '.join(missing)}."
                )
        return self


class SurfaceCoatingRequest(BaseModel):
    """Input DTO for surface-applied coatings such as bitumen tack coat emulsion."""

    treated_surface_area_m2: float = Field(gt=0)
    material_code: str = "bitumen_tack_coat"
    application_rate_kg_m2: float | None = Field(default=None, gt=0)
    wastage_allowance_pct: float | None = Field(
        default=None, ge=MIN_ALLOWANCE_PCT, le=MAX_ALLOWANCE_PCT
    )
    material_price: float | None = Field(default=None, ge=0)
    price_unit: PriceUnit = "per_kg"
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)
    db_material_override: MaterialSpec | None = None


class SurfaceCoatingResult(BaseModel):
    """Deterministic output for surface-area coating calculations."""

    material_code: str
    material_name: str
    treated_surface_area_m2: float
    application_rate_kg_m2: float
    wastage_allowance_pct: float
    applicable_allowance_factor: float
    base_mass_kg: float
    wastage_extra_kg: float
    mass_kg: float
    mass_tonnes: float
    price_per_kg: float
    price_available: bool
    is_indicative_price: bool
    price_source: str
    estimated_cost: float
    currency: str
    formula: str
    assumptions: list[str]


class NormalizedDimensionsM(BaseModel):
    """Normalized bounding dimensions in meters."""

    length_m: float = Field(gt=0)
    width_m: float = Field(gt=0)
    depth_m: float = Field(gt=0)


class EstimationResult(BaseModel):
    """Full deterministic output with calculation breakdown, formulas, and assumptions."""

    material_code: str
    material_name: str
    shape_mode: ShapeMode
    normalized_dimensions_m: NormalizedDimensionsM
    surface_area_m2: float = Field(gt=0)
    volume_m3: float = Field(gt=0)
    compacted_density_kg_m3: float = Field(gt=0)
    loose_density_kg_m3: float | None = None
    compaction_allowance_pct: float = Field(ge=0, le=100)
    wastage_allowance_pct: float = Field(ge=0, le=100)
    compaction_factor: float = Field(ge=1.0)
    wastage_factor: float = Field(ge=1.0)
    applicable_allowance_factor: float = Field(ge=1.0)
    base_mass_kg: float = Field(gt=0)
    compaction_extra_kg: float = Field(ge=0)
    wastage_extra_kg: float = Field(ge=0)
    mass_kg: float = Field(gt=0)
    mass_tonnes: float = Field(gt=0)
    price_per_kg: float = Field(ge=0)
    price_available: bool = True
    is_indicative_price: bool = True
    price_source: str = "Catalog Indicative Default"
    estimated_cost: float = Field(ge=0)
    currency: str
    measurement_verification_status: VerificationStatus
    calibration_reference: str | None = None
    breakdown: dict[str, Any]
    assumptions: list[str]
    formula_summary: dict[str, str]


def _ensure_finite(value: float, field_name: str) -> float:
    """Validate that a numeric value is finite (neither inf nor nan)."""
    if not math.isfinite(value):
        raise EstimationValidationError(
            f"Computed '{field_name}' overflows float64 limits (non-finite value).",
            details={"field": field_name, "value": str(value)},
        )
    return value


def _round_positive(value: float, decimals: int = 6, sig_figs: int = 6) -> float:
    """Round normal magnitudes to fixed decimals while preserving precision for tiny positives."""
    _ensure_finite(value, "value")
    if value <= 0.0:
        result = round(value, decimals)
    else:
        threshold = 10.0 ** (-decimals + 2)
        if abs(value) >= threshold:
            result = round(value, decimals)
        else:
            result = float(f"{value:.{sig_figs}g}")
    return _ensure_finite(result, "value")


def _validate_physical_bounds(length_m: float, width_m: float, depth_m: float) -> list[str]:
    """Validate realistic upper bounds for road cavities and return consistency warnings."""
    if length_m > MAX_POTHOLE_LENGTH_M:
        raise EstimationValidationError(
            f"length ({length_m:.2f} m) exceeds max road defect limit ({MAX_POTHOLE_LENGTH_M} m).",
            details={"field": "length_m", "value": length_m, "max_m": MAX_POTHOLE_LENGTH_M},
        )
    if width_m > MAX_POTHOLE_WIDTH_M:
        raise EstimationValidationError(
            f"width ({width_m:.2f} m) exceeds max road defect limit ({MAX_POTHOLE_WIDTH_M} m).",
            details={"field": "width_m", "value": width_m, "max_m": MAX_POTHOLE_WIDTH_M},
        )
    if depth_m > MAX_POTHOLE_DEPTH_M:
        raise EstimationValidationError(
            f"depth ({depth_m:.3f} m) exceeds max road depth limit ({MAX_POTHOLE_DEPTH_M} m).",
            details={"field": "depth_m", "value": depth_m, "max_m": MAX_POTHOLE_DEPTH_M},
        )

    warnings: list[str] = []
    if depth_m > max(length_m, width_m) * 1.5:
        warnings.append(
            f"Aspect ratio warning: depth ({depth_m:.3f} m) exceeds 1.5x horizontal span "
            f"({max(length_m, width_m):.3f} m). Verify measurement accuracy on-site."
        )
    return warnings


class MaterialEstimationEngine:
    """Strictly deterministic Python material & cost estimation engine."""

    def calculate(self, request: EstimationRequest) -> EstimationResult:
        """Execute deterministic volume, allowance, mass, and cost calculations."""
        try:
            spec = resolve_material_spec(
                request.material_code,
                compacted_density=request.compacted_density,
                density_unit=request.density_unit,
                material_price=request.material_price,
                price_unit=request.price_unit,
                compaction_allowance_pct=request.compaction_allowance_pct,
                wastage_allowance_pct=request.wastage_allowance_pct,
                currency=request.currency,
                db_override=request.db_material_override,
            )
        except UnitConversionError as exc:
            raise EstimationValidationError(exc.message, details=exc.details) from exc

        density_kg_m3 = _ensure_finite(spec.compacted_density_kg_m3, "density_kg_m3")
        price_available = spec.price_per_kg is not None
        price_per_kg = _ensure_finite(spec.price_per_kg or 0.0, "price_per_kg")

        integration: DepthIntegrationResult | None = None
        cross_section: CrossSectionIntegrationResult | None = None

        if request.shape_mode == "pixel_depth_grid":
            assert request.depth_grid_m is not None
            assert request.pixel_gsd_mm is not None
            try:
                integration = integrate_depth_grid(
                    request.depth_grid_m,
                    request.pixel_gsd_mm,
                    mask=request.mask_grid,
                )
                length_m = (
                    convert_length_to_meters(
                        request.length,
                        request.length_unit or request.dimension_unit,
                        field_name="length",
                    )
                    if request.length is not None
                    else integration.bounding_length_m
                )
                width_m = (
                    convert_length_to_meters(
                        request.width,
                        request.width_unit or request.dimension_unit,
                        field_name="width",
                    )
                    if request.width is not None
                    else integration.bounding_width_m
                )
                depth_m = (
                    convert_length_to_meters(
                        request.depth,
                        request.depth_unit or request.dimension_unit,
                        field_name="depth",
                    )
                    if request.depth is not None
                    else integration.max_depth_m
                )
            except (DepthIntegrationError, UnitConversionError) as exc:
                raise EstimationValidationError(exc.message, details=exc.details) from exc

            length_m = _ensure_finite(length_m, "length_m")
            width_m = _ensure_finite(width_m, "width_m")
            depth_m = _ensure_finite(depth_m, "depth_m")
            volume_m3 = _ensure_finite(integration.volume_m3, "volume_m3")
            surface_area_m2 = _ensure_finite(integration.surface_area_m2, "surface_area_m2")
            volume_formula = (
                "Volume = sum(depth_grid_m[r][c] * (pixel_gsd_mm / 1000)^2 for masked cells)"
            )
        elif request.shape_mode == "cross_section":
            assert request.station_positions_m is not None
            assert request.station_widths_m is not None
            assert request.station_depths_m is not None
            try:
                cross_section = integrate_cross_sections(
                    request.station_positions_m,
                    request.station_widths_m,
                    request.station_depths_m,
                )
            except DepthIntegrationError as exc:
                raise EstimationValidationError(exc.message, details=exc.details) from exc

            length_m = _ensure_finite(cross_section.length_m, "length_m")
            width_m = _ensure_finite(cross_section.max_width_m, "width_m")
            depth_m = _ensure_finite(cross_section.max_depth_m, "depth_m")
            surface_area_m2 = _ensure_finite(cross_section.surface_area_m2, "surface_area_m2")
            volume_m3 = _ensure_finite(cross_section.volume_m3, "volume_m3")
            volume_formula = "Volume = sum(0.5 * (A_i + A_{i-1}) * dx) trapezoidal profile"
        else:
            assert request.length is not None
            assert request.width is not None
            assert request.depth is not None
            try:
                length_m = convert_length_to_meters(
                    request.length,
                    request.length_unit or request.dimension_unit,
                    field_name="length",
                )
                width_m = convert_length_to_meters(
                    request.width,
                    request.width_unit or request.dimension_unit,
                    field_name="width",
                )
                depth_m = convert_length_to_meters(
                    request.depth,
                    request.depth_unit or request.dimension_unit,
                    field_name="depth",
                )
            except UnitConversionError as exc:
                raise EstimationValidationError(exc.message, details=exc.details) from exc

            length_m = _ensure_finite(length_m, "length_m")
            width_m = _ensure_finite(width_m, "width_m")
            depth_m = _ensure_finite(depth_m, "depth_m")

            if request.shape_mode == "bowl_paraboloid":
                surface_area_m2 = _ensure_finite(
                    (math.pi / 4.0) * length_m * width_m,
                    "surface_area_m2",
                )
                # Parabolic / tapered bowl volume = 0.5 * ellipse_area * max_depth
                volume_m3 = _ensure_finite(0.5 * surface_area_m2 * depth_m, "volume_m3")
                volume_formula = "Volume = 0.5 * (pi / 4) * Length_m * Width_m * MaxDepth_m"
            elif request.shape_mode == "elliptical":
                surface_area_m2 = _ensure_finite(
                    (math.pi / 4.0) * length_m * width_m,
                    "surface_area_m2",
                )
                volume_m3 = _ensure_finite(surface_area_m2 * depth_m, "volume_m3")
                volume_formula = "Volume = (pi / 4) * Length_m * Width_m * AvgDepth_m"
            else:
                surface_area_m2 = _ensure_finite(length_m * width_m, "surface_area_m2")
                volume_m3 = _ensure_finite(surface_area_m2 * depth_m, "volume_m3")
                volume_formula = "Volume = Length_m * Width_m * AvgDepth_m"

        consistency_warnings = _validate_physical_bounds(length_m, width_m, depth_m)

        compaction_pct = spec.compaction_allowance_pct
        wastage_pct = spec.wastage_allowance_pct
        compaction_factor = _ensure_finite(1.0 + (compaction_pct / 100.0), "compaction_factor")
        wastage_factor = _ensure_finite(1.0 + (wastage_pct / 100.0), "wastage_factor")
        applicable_allowance_factor = _ensure_finite(
            compaction_factor * wastage_factor,
            "applicable_allowance_factor",
        )

        base_mass_kg = _ensure_finite(volume_m3 * density_kg_m3, "base_mass_kg")
        compacted_mass_kg = _ensure_finite(
            base_mass_kg * compaction_factor,
            "compacted_mass_kg",
        )
        compaction_extra_kg = _ensure_finite(
            compacted_mass_kg - base_mass_kg,
            "compaction_extra_kg",
        )
        mass_kg = _ensure_finite(compacted_mass_kg * wastage_factor, "mass_kg")
        wastage_extra_kg = _ensure_finite(mass_kg - compacted_mass_kg, "wastage_extra_kg")
        mass_tonnes = _ensure_finite(mass_kg / 1000.0, "mass_tonnes")

        raw_estimated_cost = _ensure_finite(mass_kg * price_per_kg, "estimated_cost")
        estimated_cost = _ensure_finite(round(raw_estimated_cost, 2), "estimated_cost")

        assumptions = self._build_assumptions(
            request=request,
            spec=spec,
            compaction_pct=compaction_pct,
            wastage_pct=wastage_pct,
            density=density_kg_m3,
            price=price_per_kg,
            price_available=price_available,
            currency=spec.currency,
            integration=integration,
            cross_section=cross_section,
            consistency_warnings=consistency_warnings,
        )

        breakdown: dict[str, Any] = {
            "shape_mode": request.shape_mode,
            "surface_area_m2": _round_positive(surface_area_m2, 6),
            "volume_m3": _round_positive(volume_m3, 6),
            "compacted_density_kg_m3": _round_positive(density_kg_m3, 4),
            "loose_density_kg_m3": spec.loose_density_kg_m3,
            "base_mass_kg": _round_positive(base_mass_kg, 4),
            "compaction_allowance_pct": compaction_pct,
            "compaction_factor": round(compaction_factor, 6),
            "compaction_extra_kg": _round_positive(compaction_extra_kg, 4),
            "wastage_allowance_pct": wastage_pct,
            "wastage_factor": round(wastage_factor, 6),
            "wastage_extra_kg": _round_positive(wastage_extra_kg, 4),
            "applicable_allowance_factor": round(applicable_allowance_factor, 6),
            "total_mass_kg": _round_positive(mass_kg, 4),
            "total_mass_tonnes": _round_positive(mass_tonnes, 6),
            "price_per_kg": _round_positive(price_per_kg, 4),
            "price_available": price_available,
            "is_indicative_price": spec.is_indicative_price,
            "price_source": spec.price_source,
            "estimated_cost": estimated_cost,
            "currency": spec.currency,
            "measurement_verification_status": request.measurement_verification_status,
            "measurement_source": request.measurement_source,
            "deterministic_engine": True,
            "llm_involved": False,
        }
        if integration is not None:
            breakdown["pixel_depth_integration"] = {
                "integration_method": "pixel_depth_grid_riemann_sum",
                "pixel_gsd_mm": integration.pixel_gsd_mm,
                "cell_area_m2": integration.cell_area_m2,
                "grid_rows": integration.grid_rows,
                "grid_cols": integration.grid_cols,
                "total_cells": integration.total_cells,
                "masked_cell_count": integration.masked_cell_count,
                "mean_depth_m": _round_positive(integration.mean_depth_m, 6),
                "max_depth_m": _round_positive(integration.max_depth_m, 6),
            }
        if cross_section is not None:
            breakdown["cross_section_integration"] = {
                "station_count": cross_section.station_count,
                "mean_depth_m": _round_positive(cross_section.mean_depth_m, 6),
                "max_depth_m": _round_positive(cross_section.max_depth_m, 6),
            }

        formula_summary = {
            "volume": volume_formula,
            "base_mass": "BaseMass_kg = CompactedVolume_m3 * VerifiedCompactedDensity_kg_m3",
            "allowance_factor": (
                "AllowanceFactor = (1 + ExtraCompactionPct / 100) * (1 + WastagePct / 100)"
            ),
            "mass": "Mass_kg = BaseMass_kg * AllowanceFactor",
            "cost": "Cost = round(Mass_kg * PricePerKg, 2)",
        }

        return EstimationResult(
            material_code=spec.code,
            material_name=spec.name,
            shape_mode=request.shape_mode,
            normalized_dimensions_m=NormalizedDimensionsM(
                length_m=_round_positive(length_m, 6),
                width_m=_round_positive(width_m, 6),
                depth_m=_round_positive(depth_m, 6),
            ),
            surface_area_m2=_round_positive(surface_area_m2, 6),
            volume_m3=_round_positive(volume_m3, 6),
            compacted_density_kg_m3=_round_positive(density_kg_m3, 4),
            loose_density_kg_m3=spec.loose_density_kg_m3,
            compaction_allowance_pct=compaction_pct,
            wastage_allowance_pct=wastage_pct,
            compaction_factor=round(compaction_factor, 6),
            wastage_factor=round(wastage_factor, 6),
            applicable_allowance_factor=round(applicable_allowance_factor, 6),
            base_mass_kg=_round_positive(base_mass_kg, 4),
            compaction_extra_kg=_round_positive(compaction_extra_kg, 4),
            wastage_extra_kg=_round_positive(wastage_extra_kg, 4),
            mass_kg=_round_positive(mass_kg, 4),
            mass_tonnes=_round_positive(mass_tonnes, 6),
            price_per_kg=_round_positive(price_per_kg, 4),
            price_available=price_available,
            is_indicative_price=spec.is_indicative_price,
            price_source=spec.price_source,
            estimated_cost=estimated_cost,
            currency=spec.currency,
            measurement_verification_status=request.measurement_verification_status,
            calibration_reference=request.calibration_reference,
            breakdown=breakdown,
            assumptions=assumptions,
            formula_summary=formula_summary,
        )

    def calculate_surface_coating(
        self, request: SurfaceCoatingRequest
    ) -> SurfaceCoatingResult:
        """Compute tack coat / surface emulsion mass from treated area and application rate."""
        spec = resolve_material_spec(
            request.material_code,
            application_rate_kg_m2=request.application_rate_kg_m2,
            material_price=request.material_price,
            price_unit=request.price_unit,
            wastage_allowance_pct=request.wastage_allowance_pct,
            currency=request.currency,
            db_override=request.db_material_override,
        )
        rate = _ensure_finite(
            spec.application_rate_kg_m2 or 0.35, "application_rate_kg_m2"
        )
        area_m2 = _ensure_finite(request.treated_surface_area_m2, "treated_surface_area_m2")
        wastage_pct = spec.wastage_allowance_pct
        factor = _ensure_finite(1.0 + (wastage_pct / 100.0), "applicable_allowance_factor")

        base_mass_kg = _ensure_finite(area_m2 * rate, "base_mass_kg")
        mass_kg = _ensure_finite(base_mass_kg * factor, "mass_kg")
        wastage_extra_kg = _ensure_finite(mass_kg - base_mass_kg, "wastage_extra_kg")
        mass_tonnes = _ensure_finite(mass_kg / 1000.0, "mass_tonnes")

        price_available = spec.price_per_kg is not None
        price_per_kg = _ensure_finite(spec.price_per_kg or 0.0, "price_per_kg")
        estimated_cost = _ensure_finite(round(mass_kg * price_per_kg, 2), "estimated_cost")

        assumptions = [
            f"Tack coat calculated from treated surface area ({area_m2:.4f} m2) * "
            f"application rate ({rate:.3f} kg/m2), never as a percentage of asphalt mass.",
            f"Explicit spray/edge wastage allowance: {wastage_pct:.1f}%.",
        ]
        if not price_available:
            assumptions.append(
                "Unit price unavailable in material catalog; cost shown as indicative 0."
            )
        elif spec.is_indicative_price:
            assumptions.append(
                f"Unit price {price_per_kg:.4f} {spec.currency}/kg is a catalog indicative default."
            )

        return SurfaceCoatingResult(
            material_code=spec.code,
            material_name=spec.name,
            treated_surface_area_m2=_round_positive(area_m2, 6),
            application_rate_kg_m2=_round_positive(rate, 4),
            wastage_allowance_pct=wastage_pct,
            applicable_allowance_factor=round(factor, 6),
            base_mass_kg=_round_positive(base_mass_kg, 4),
            wastage_extra_kg=_round_positive(wastage_extra_kg, 4),
            mass_kg=_round_positive(mass_kg, 4),
            mass_tonnes=_round_positive(mass_tonnes, 6),
            price_per_kg=_round_positive(price_per_kg, 4),
            price_available=price_available,
            is_indicative_price=spec.is_indicative_price,
            price_source=spec.price_source,
            estimated_cost=estimated_cost,
            currency=spec.currency,
            formula="TackMass_kg = TreatedArea_m2 * ApplicationRate_kg_m2 * (1 + WastagePct / 100)",
            assumptions=assumptions,
        )

    @staticmethod
    def _build_assumptions(
        *,
        request: EstimationRequest,
        spec: MaterialSpec,
        compaction_pct: float,
        wastage_pct: float,
        density: float,
        price: float,
        price_available: bool,
        currency: str,
        integration: DepthIntegrationResult | None,
        cross_section: CrossSectionIntegrationResult | None,
        consistency_warnings: list[str],
    ) -> list[str]:
        assumptions: list[str] = list(consistency_warnings)

        if request.measurement_verification_status == "physically_verified":
            cal_note = (
                f" (calibration reference: {request.calibration_reference})"
                if request.calibration_reference
                else ""
            )
            assumptions.append(
                f"Dimensions marked physically_verified by field/calibrated measurement{cal_note}."
            )
        else:
            assumptions.append(
                "Dimensions marked estimated (not physically field-verified); "
                "confirm cavity bounds on-site prior to material dispatch."
            )

        if spec.is_reference_preset and not spec.density_overridden:
            assumptions.append(
                f"Compacted density {density:.2f} kg/m3 uses catalog reference default "
                f"({spec.specification_reference or spec.name})."
            )
        else:
            assumptions.append(
                f"Compacted density {density:.2f} kg/m3 supplied via verified/explicit override."
            )

        if not price_available:
            assumptions.append(
                "Material unit price unavailable; cost estimation omitted/indicative."
            )
        elif spec.is_reference_preset and not spec.price_overridden and spec.is_indicative_price:
            assumptions.append(
                f"Unit material price {price:.4f} {currency}/kg uses catalog indicative default "
                "(material cost only; excludes labor, mobilization, and traffic control)."
            )
        else:
            assumptions.append(
                f"Unit material price {price:.4f} {currency}/kg ({spec.price_source})."
            )

        if compaction_pct == 0.0:
            assumptions.append(
                f"Applied wastage/overfill allowance={wastage_pct:.2f}% on verified compacted mix "
                "(no redundant compaction multiplier on compacted density)."
            )
        else:
            assumptions.append(
                f"Applied allowances: extra_compaction={compaction_pct:.2f}% "
                f"and wastage={wastage_pct:.2f}%."
            )

        if integration is not None:
            assumptions.append(
                f"Volume integrated over {integration.masked_cell_count} of "
                f"{integration.total_cells} depth-grid cells at {integration.pixel_gsd_mm:.3f} "
                "mm/pixel ground sampling distance."
            )
        elif cross_section is not None:
            assumptions.append(
                f"Volume integrated across {cross_section.station_count} cross-section stations."
            )
        elif request.shape_mode == "bowl_paraboloid":
            assumptions.append(
                "Cavity modeled as tapered parabolic bowl (0.5 * (pi/4) * L * W * MaxDepth)."
            )
        elif request.shape_mode == "elliptical":
            assumptions.append(
                "Cavity approximated as flat-bottomed ellipse ((pi/4) * L * W * AvgDepth)."
            )
        else:
            assumptions.append(
                "Cavity approximated as a rectangular prism (L * W * AvgDepth)."
            )

        return assumptions
