"""Reference material catalog and override resolution synced with core constants."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, Field

from app.core.constants import (
    DEFAULT_COMPACTION_ALLOWANCE_PCT,
    DEFAULT_CURRENCY,
    DEFAULT_TACK_COAT_RATE_KG_M2,
    DEFAULT_WASTAGE_ALLOWANCE_PCT,
    MATERIAL_PRESETS,
    MaterialPresetConstant,
)
from app.core.exceptions import ValidationAppError
from app.services.estimation.units import convert_density_to_kg_m3, convert_price_to_per_kg

MATERIAL_CODE_ALIASES: Final[dict[str, str]] = {
    "cold_patch_asphalt": "cold_mix_asphalt",
    "polymer_modified_asphalt": "polymer_modified_bitumen",
    "concrete_patch": "rapid_set_concrete",
    "tack_coat_emulsion": "bitumen_tack_coat",
    "base_aggregate": "granular_base_aggregate",
    "crushed_stone_base": "granular_base_aggregate",
}


class UnknownMaterialError(ValidationAppError, ValueError):
    """Raised when an unknown material code is provided without custom density."""


class MaterialSpec(BaseModel):
    """Resolved material specification used by the deterministic estimation engine."""

    code: str
    name: str
    category: str = "custom"
    material_type: str = "standard"
    compacted_density_kg_m3: float = Field(gt=0)
    loose_density_kg_m3: float | None = Field(default=None, gt=0)
    application_rate_kg_m2: float | None = Field(default=None, gt=0)
    price_per_kg: float | None = Field(default=None, ge=0)
    compaction_allowance_pct: float = Field(ge=0, le=100)
    wastage_allowance_pct: float = Field(ge=0, le=100)
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)
    specification_reference: str = ""
    specifications: str = ""
    is_reference_preset: bool = True
    is_indicative_price: bool = True
    price_source: str = "Catalog Indicative Default"
    density_overridden: bool = False
    price_overridden: bool = False


def _from_constant(
    preset: MaterialPresetConstant, *, currency: str = DEFAULT_CURRENCY
) -> MaterialSpec:
    return MaterialSpec(
        code=preset.code,
        name=preset.name,
        category=preset.category,
        material_type=preset.material_type,
        compacted_density_kg_m3=preset.compacted_density_kg_m3,
        loose_density_kg_m3=preset.loose_density_kg_m3,
        application_rate_kg_m2=preset.application_rate_kg_m2,
        price_per_kg=preset.default_price_per_kg,
        compaction_allowance_pct=preset.default_compaction_allowance_pct,
        wastage_allowance_pct=preset.default_wastage_allowance_pct,
        currency=currency.upper(),
        specification_reference=preset.specification_reference,
        specifications=preset.specifications,
        is_reference_preset=True,
        is_indicative_price=True,
        price_source="Catalog Indicative Default",
    )


def normalize_material_code(material_code: str) -> str:
    """Normalize a material code and map documented aliases to canonical preset codes."""
    cleaned = material_code.strip().lower()
    return MATERIAL_CODE_ALIASES.get(cleaned, cleaned)


def list_material_presets() -> list[MaterialSpec]:
    """Return all canonical reference material presets."""
    return [_from_constant(preset) for preset in MATERIAL_PRESETS.values()]


def get_material_preset(material_code: str) -> MaterialSpec | None:
    """Look up a reference material preset by code or known alias."""
    canonical = normalize_material_code(material_code)
    preset = MATERIAL_PRESETS.get(canonical)
    if preset is None:
        return None
    return _from_constant(preset)


def resolve_material_spec(
    material_code: str,
    *,
    compacted_density: float | None = None,
    density_unit: str = "kg/m3",
    material_price: float | None = None,
    price_unit: str = "per_kg",
    compaction_allowance_pct: float | None = None,
    wastage_allowance_pct: float | None = None,
    application_rate_kg_m2: float | None = None,
    currency: str = DEFAULT_CURRENCY,
    material_name: str | None = None,
    db_override: MaterialSpec | None = None,
) -> MaterialSpec:
    """Resolve a MaterialSpec from DB/reference presets plus explicit request overrides."""
    cleaned_code = material_code.strip().lower()
    if not cleaned_code:
        raise UnknownMaterialError(
            "material_code must be a non-empty string.",
            details={"field": "material_code"},
        )

    preset = db_override or get_material_preset(cleaned_code)
    normalized_currency = (currency or DEFAULT_CURRENCY).strip().upper()
    if len(normalized_currency) != 3:
        raise UnknownMaterialError(
            "currency must be a 3-letter ISO currency code.",
            details={"field": "currency", "value": currency},
        )

    if preset is None:
        if compacted_density is None:
            raise UnknownMaterialError(
                f"Unknown material_code '{material_code}'. Supply a known preset "
                f"({', '.join(MATERIAL_PRESETS)}) or provide compacted_density.",
                details={
                    "material_code": material_code,
                    "known_presets": list(MATERIAL_PRESETS.keys()),
                },
            )
        resolved_density = convert_density_to_kg_m3(
            compacted_density, density_unit, field_name="compacted_density"
        )
        resolved_price = (
            convert_price_to_per_kg(material_price, price_unit, field_name="material_price")
            if material_price is not None
            else None
        )
        resolved_compaction = (
            float(compaction_allowance_pct)
            if compaction_allowance_pct is not None
            else DEFAULT_COMPACTION_ALLOWANCE_PCT
        )
        resolved_wastage = (
            float(wastage_allowance_pct)
            if wastage_allowance_pct is not None
            else DEFAULT_WASTAGE_ALLOWANCE_PCT
        )
        return MaterialSpec(
            code=cleaned_code,
            name=material_name or cleaned_code.replace("_", " ").title(),
            category="custom",
            compacted_density_kg_m3=resolved_density,
            application_rate_kg_m2=application_rate_kg_m2,
            price_per_kg=resolved_price,
            compaction_allowance_pct=resolved_compaction,
            wastage_allowance_pct=resolved_wastage,
            currency=normalized_currency,
            specification_reference="Caller custom specification",
            specifications="Custom material specification supplied by caller.",
            is_reference_preset=False,
            is_indicative_price=resolved_price is None,
            price_source="Caller Override" if resolved_price is not None else "Price Unavailable",
            density_overridden=True,
            price_overridden=material_price is not None,
        )

    resolved_density = (
        convert_density_to_kg_m3(compacted_density, density_unit, field_name="compacted_density")
        if compacted_density is not None
        else preset.compacted_density_kg_m3
    )
    resolved_price = (
        convert_price_to_per_kg(material_price, price_unit, field_name="material_price")
        if material_price is not None
        else preset.price_per_kg
    )
    resolved_compaction = (
        float(compaction_allowance_pct)
        if compaction_allowance_pct is not None
        else preset.compaction_allowance_pct
    )
    resolved_wastage = (
        float(wastage_allowance_pct)
        if wastage_allowance_pct is not None
        else preset.wastage_allowance_pct
    )
    resolved_app_rate = (
        float(application_rate_kg_m2)
        if application_rate_kg_m2 is not None
        else preset.application_rate_kg_m2
        or (DEFAULT_TACK_COAT_RATE_KG_M2 if preset.category == "emulsion" else None)
    )

    return MaterialSpec(
        code=preset.code,
        name=material_name or preset.name,
        category=preset.category,
        material_type=preset.material_type,
        compacted_density_kg_m3=resolved_density,
        loose_density_kg_m3=preset.loose_density_kg_m3,
        application_rate_kg_m2=resolved_app_rate,
        price_per_kg=resolved_price,
        compaction_allowance_pct=resolved_compaction,
        wastage_allowance_pct=resolved_wastage,
        currency=normalized_currency,
        specification_reference=preset.specification_reference,
        specifications=preset.specifications,
        is_reference_preset=preset.is_reference_preset,
        is_indicative_price=False if material_price is not None else preset.is_indicative_price,
        price_source="Caller Override" if material_price is not None else preset.price_source,
        density_overridden=compacted_density is not None,
        price_overridden=material_price is not None,
    )
