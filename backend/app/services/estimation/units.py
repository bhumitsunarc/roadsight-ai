"""Deterministic unit normalization utilities for the material estimation engine."""

from __future__ import annotations

import math
from typing import Literal

from app.core.constants import DENSITY_TO_KG_PER_M3, LENGTH_TO_METERS, PRICE_TO_PER_KG
from app.core.exceptions import ValidationAppError

LengthUnit = Literal["mm", "cm", "m", "in", "ft"]
DensityUnit = Literal["kg/m3", "g/cm3", "t/m3", "lb/ft3"]
PriceUnit = Literal["per_kg", "per_tonne", "per_lb"]


class UnitConversionError(ValidationAppError, ValueError):
    """Raised when an unknown unit or invalid numeric value is supplied."""


def _validate_finite_number(value: float, field_name: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UnitConversionError(
            f"{field_name} must be a numeric value.",
            details={"field": field_name, "value": repr(value)},
        )
    numeric = float(value)
    if not math.isfinite(numeric):
        raise UnitConversionError(
            f"{field_name} must be finite.",
            details={"field": field_name, "value": repr(value)},
        )
    if allow_zero:
        if numeric < 0:
            raise UnitConversionError(
                f"{field_name} must be greater than or equal to 0.",
                details={"field": field_name, "value": numeric},
            )
    elif numeric <= 0:
        raise UnitConversionError(
            f"{field_name} must be greater than 0.",
            details={"field": field_name, "value": numeric},
        )
    return numeric


def convert_length_to_meters(value: float, unit: str, *, field_name: str = "dimension") -> float:
    """Convert a positive length measurement into meters."""
    numeric = _validate_finite_number(value, field_name, allow_zero=False)
    normalized_unit = unit.strip().lower()
    factor = LENGTH_TO_METERS.get(normalized_unit)
    if factor is None:
        raise UnitConversionError(
            f"Unsupported length unit '{unit}'. Allowed units: {', '.join(LENGTH_TO_METERS)}.",
            details={"field": field_name, "unit": unit, "allowed_units": list(LENGTH_TO_METERS)},
        )
    return numeric * factor


def convert_density_to_kg_m3(value: float, unit: str, *, field_name: str = "density") -> float:
    """Convert a positive material density into kg/m3."""
    numeric = _validate_finite_number(value, field_name, allow_zero=False)
    normalized_unit = unit.strip().lower()
    factor = DENSITY_TO_KG_PER_M3.get(normalized_unit)
    if factor is None:
        raise UnitConversionError(
            f"Unsupported density unit '{unit}'. Allowed units: {', '.join(DENSITY_TO_KG_PER_M3)}.",
            details={
                "field": field_name,
                "unit": unit,
                "allowed_units": list(DENSITY_TO_KG_PER_M3),
            },
        )
    return numeric * factor


def convert_price_to_per_kg(value: float, unit: str, *, field_name: str = "price") -> float:
    """Convert a non-negative material price into currency per kg."""
    numeric = _validate_finite_number(value, field_name, allow_zero=True)
    normalized_unit = unit.strip().lower()
    factor = PRICE_TO_PER_KG.get(normalized_unit)
    if factor is None:
        raise UnitConversionError(
            f"Unsupported price unit '{unit}'. Allowed units: {', '.join(PRICE_TO_PER_KG)}.",
            details={"field": field_name, "unit": unit, "allowed_units": list(PRICE_TO_PER_KG)},
        )
    return numeric * factor
