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
    DepthIntegrationError,
    DepthIntegrationResult,
    integrate_depth_grid,
)
from app.services.estimation.materials import resolve_material_spec
from app.services.estimation.units import (
    DensityUnit,
    LengthUnit,
    PriceUnit,
    UnitConversionError,
    convert_length_to_meters,
)

ShapeMode = Literal["rectangular", "elliptical", "pixel_depth_grid"]
VerificationStatus = Literal["estimated", "physically_verified"]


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

    @model_validator(mode="after")
    def _validate_shape_inputs(self) -> EstimationRequest:
        if self.shape_mode == "pixel_depth_grid":
            if self.depth_grid_m is None or self.pixel_gsd_mm is None:
                raise ValueError(
                    "depth_grid_m and pixel_gsd_mm are required when shape_mode='pixel_depth_grid'."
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
    volume_m3: float = Field(gt=0)
    compacted_density_kg_m3: float = Field(gt=0)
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
            )
        except UnitConversionError as exc:
            raise EstimationValidationError(exc.message, details=exc.details) from exc

        density_kg_m3 = _ensure_finite(spec.compacted_density_kg_m3, "density_kg_m3")
        price_per_kg = _ensure_finite(spec.price_per_kg, "price_per_kg")

        integration: DepthIntegrationResult | None = None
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
            if request.shape_mode == "elliptical":
                surface_area_m2 = _ensure_finite(
                    (math.pi / 4.0) * length_m * width_m,
                    "surface_area_m2",
                )
                volume_m3 = _ensure_finite(surface_area_m2 * depth_m, "volume_m3")
                volume_formula = "Volume = (pi / 4) * Length_m * Width_m * Depth_m"
            else:
                surface_area_m2 = _ensure_finite(length_m * width_m, "surface_area_m2")
                volume_m3 = _ensure_finite(surface_area_m2 * depth_m, "volume_m3")
                volume_formula = "Volume = Length_m * Width_m * Depth_m"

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
            spec_is_preset=spec.is_reference_preset,
            density_overridden=spec.density_overridden,
            price_overridden=spec.price_overridden,
            compaction_pct=compaction_pct,
            wastage_pct=wastage_pct,
            density=density_kg_m3,
            price=price_per_kg,
            currency=spec.currency,
            integration=integration,
        )

        breakdown: dict[str, Any] = {
            "shape_mode": request.shape_mode,
            "surface_area_m2": _round_positive(surface_area_m2, 6),
            "volume_m3": _round_positive(volume_m3, 6),
            "compacted_density_kg_m3": _round_positive(density_kg_m3, 4),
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
            "estimated_cost": estimated_cost,
            "currency": spec.currency,
            "measurement_verification_status": request.measurement_verification_status,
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

        formula_summary = {
            "volume": volume_formula,
            "base_mass": "BaseMass_kg = Volume_m3 * CompactedDensity_kg_m3",
            "allowance_factor": (
                "AllowanceFactor = (1 + CompactionPct / 100) * (1 + WastagePct / 100)"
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
            volume_m3=_round_positive(volume_m3, 6),
            compacted_density_kg_m3=_round_positive(density_kg_m3, 4),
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
            estimated_cost=estimated_cost,
            currency=spec.currency,
            measurement_verification_status=request.measurement_verification_status,
            calibration_reference=request.calibration_reference,
            breakdown=breakdown,
            assumptions=assumptions,
            formula_summary=formula_summary,
        )

    @staticmethod
    def _build_assumptions(
        *,
        request: EstimationRequest,
        spec_is_preset: bool,
        density_overridden: bool,
        price_overridden: bool,
        compaction_pct: float,
        wastage_pct: float,
        density: float,
        price: float,
        currency: str,
        integration: DepthIntegrationResult | None,
    ) -> list[str]:
        assumptions: list[str] = []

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

        if spec_is_preset and not density_overridden:
            assumptions.append(
                f"Compacted density {density:.2f} kg/m3 uses catalog reference default."
            )
        else:
            assumptions.append(
                f"Compacted density {density:.2f} kg/m3 supplied via explicit request override."
            )

        if spec_is_preset and not price_overridden:
            assumptions.append(
                f"Unit material price {price:.4f} {currency}/kg uses catalog reference default "
                "(material cost only; excludes labor, mobilization, and traffic control)."
            )
        else:
            assumptions.append(
                f"Unit material price {price:.4f} {currency}/kg supplied via explicit request "
                "override (material cost only)."
            )

        assumptions.append(
            f"Applied compound allowances: compaction={compaction_pct:.2f}% "
            f"and wastage={wastage_pct:.2f}%."
        )

        if integration is not None:
            assumptions.append(
                f"Volume integrated over {integration.masked_cell_count} of "
                f"{integration.total_cells} depth-grid cells at {integration.pixel_gsd_mm:.3f} "
                "mm/pixel ground sampling distance."
            )
        elif request.shape_mode == "elliptical":
            assumptions.append(
                "Cavity approximated as a uniform-depth elliptic cylinder ((pi/4) * L * W * D)."
            )
        else:
            assumptions.append(
                "Cavity approximated as a rectangular prism (L * W * D)."
            )

        return assumptions
