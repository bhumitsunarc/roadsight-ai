"""Pydantic v2 schemas for deterministic repair material and cost estimation."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.constants import DEFAULT_CURRENCY, MAX_ALLOWANCE_PCT, MIN_ALLOWANCE_PCT
from app.services.estimation.engine import (
    NormalizedDimensionsM,
    ShapeMode,
    VerificationStatus,
)
from app.services.estimation.units import DensityUnit, LengthUnit, PriceUnit


class EstimateCalculateRequest(BaseModel):
    """Request payload for POST /api/v1/estimates/calculate."""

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
    material_code: str = Field(default="hot_mix_asphalt", min_length=1, max_length=64)
    compacted_density: float | None = Field(default=None, gt=0)
    density_unit: DensityUnit = "kg/m3"
    material_price: float | None = Field(default=None, ge=0)
    price_unit: PriceUnit = "per_kg"
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)
    region: str = Field(default="global", min_length=1, max_length=120)
    project_id: UUID | None = None
    compaction_allowance_pct: float | None = Field(
        default=None, ge=MIN_ALLOWANCE_PCT, le=MAX_ALLOWANCE_PCT
    )
    wastage_allowance_pct: float | None = Field(
        default=None, ge=MIN_ALLOWANCE_PCT, le=MAX_ALLOWANCE_PCT
    )
    measurement_verification_status: VerificationStatus = "estimated"
    calibration_reference: str | None = Field(default=None, max_length=200)
    measurement_source: str = Field(default="manual", max_length=64)
    pothole_id: UUID | None = None
    persist: bool = False

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("currency must be a 3-letter ISO currency code.")
        return cleaned

    @model_validator(mode="after")
    def _validate_shape_inputs(self) -> EstimateCalculateRequest:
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


class EstimateCalculateResponse(BaseModel):
    """Deterministic estimation breakdown returned by POST /api/v1/estimates/calculate."""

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
    applicable_allowance_factor: float = Field(ge=1.0)
    base_mass_kg: float = Field(gt=0)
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
    estimate_id: UUID | None = None
