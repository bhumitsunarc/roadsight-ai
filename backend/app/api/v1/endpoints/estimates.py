"""Deterministic repair material quantity and cost estimation endpoint."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import InterfaceError, OperationalError

from app.api.deps import get_app_settings, get_estimation_engine
from app.api.v1.endpoints.materials import load_db_material_specs
from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailableError, NotFoundError
from app.db.session import get_session_factory
from app.models.estimate import Estimate
from app.models.material import Material
from app.models.pothole import Pothole
from app.schemas.estimate import EstimateCalculateRequest, EstimateCalculateResponse
from app.services.estimation import (
    EstimationRequest,
    MaterialEstimationEngine,
    normalize_material_code,
)

router = APIRouter(prefix="/estimates", tags=["Estimates"])


@router.post(
    "/calculate",
    response_model=EstimateCalculateResponse,
    summary="Calculate deterministic repair material quantities and cost",
)
def calculate_estimate(
    payload: EstimateCalculateRequest,
    engine: MaterialEstimationEngine = Depends(get_estimation_engine),
    settings: Settings = Depends(get_app_settings),
) -> EstimateCalculateResponse:
    """Compute deterministic volume, mass, allowances, and cost without LLM arithmetic."""
    factory = get_session_factory(settings)
    db_spec = None
    if factory is not None:
        try:
            with factory() as db:
                specs = load_db_material_specs(
                    db,
                    currency=payload.currency,
                    region=payload.region,
                    project_id=payload.project_id,
                )
                db_spec = specs.get(normalize_material_code(payload.material_code))
        except (OperationalError, InterfaceError):
            db_spec = None

    est_request = EstimationRequest(
        length=payload.length,
        width=payload.width,
        depth=payload.depth,
        dimension_unit=payload.dimension_unit,
        length_unit=payload.length_unit,
        width_unit=payload.width_unit,
        depth_unit=payload.depth_unit,
        shape_mode=payload.shape_mode,
        depth_grid_m=payload.depth_grid_m,
        mask_grid=payload.mask_grid,
        pixel_gsd_mm=payload.pixel_gsd_mm,
        station_positions_m=payload.station_positions_m,
        station_widths_m=payload.station_widths_m,
        station_depths_m=payload.station_depths_m,
        material_code=payload.material_code,
        compacted_density=payload.compacted_density,
        density_unit=payload.density_unit,
        material_price=payload.material_price,
        price_unit=payload.price_unit,
        currency=payload.currency,
        compaction_allowance_pct=payload.compaction_allowance_pct,
        wastage_allowance_pct=payload.wastage_allowance_pct,
        measurement_verification_status=payload.measurement_verification_status,
        calibration_reference=payload.calibration_reference,
        measurement_source=payload.measurement_source,
        db_material_override=db_spec,
    )
    result = engine.calculate(est_request)

    estimate_id: uuid.UUID | None = None
    if payload.persist:
        if factory is None:
            raise DatabaseUnavailableError(
                "Database is not configured. Set DATABASE_URL to persist estimates."
            )

        with factory() as db:
            try:
                inspection_id: uuid.UUID | None = None
                if payload.pothole_id is not None:
                    pothole = db.get(Pothole, payload.pothole_id)
                    if pothole is None:
                        raise NotFoundError(
                            f"Pothole '{payload.pothole_id}' was not found.",
                            details={"pothole_id": str(payload.pothole_id)},
                        )
                    inspection_id = pothole.inspection_id

                material = db.scalar(
                    select(Material).where(Material.code == result.material_code)
                )

                estimate_row = Estimate(
                    inspection_id=inspection_id,
                    pothole_id=payload.pothole_id,
                    material_id=material.id if material is not None else None,
                    material_code=result.material_code,
                    material_name=result.material_name,
                    volume_m3=result.volume_m3,
                    compacted_density_kg_m3=result.compacted_density_kg_m3,
                    compaction_allowance_pct=result.compaction_allowance_pct,
                    wastage_allowance_pct=result.wastage_allowance_pct,
                    applicable_allowance_factor=result.applicable_allowance_factor,
                    mass_kg=result.mass_kg,
                    price_per_kg=Decimal(str(result.price_per_kg)),
                    estimated_cost=Decimal(str(result.estimated_cost)),
                    currency=result.currency,
                    verification_status=result.measurement_verification_status,
                    breakdown_json=result.breakdown,
                    assumptions_json=result.assumptions,
                )
                db.add(estimate_row)
                db.commit()
                db.refresh(estimate_row)
                estimate_id = estimate_row.id
            except (OperationalError, InterfaceError) as exc:
                db.rollback()
                raise DatabaseUnavailableError(
                    "Database is configured but currently unreachable."
                ) from exc

    return EstimateCalculateResponse(
        material_code=result.material_code,
        material_name=result.material_name,
        shape_mode=result.shape_mode,
        normalized_dimensions_m=result.normalized_dimensions_m,
        surface_area_m2=result.surface_area_m2,
        volume_m3=result.volume_m3,
        compacted_density_kg_m3=result.compacted_density_kg_m3,
        loose_density_kg_m3=result.loose_density_kg_m3,
        compaction_allowance_pct=result.compaction_allowance_pct,
        wastage_allowance_pct=result.wastage_allowance_pct,
        applicable_allowance_factor=result.applicable_allowance_factor,
        base_mass_kg=result.base_mass_kg,
        mass_kg=result.mass_kg,
        mass_tonnes=result.mass_tonnes,
        price_per_kg=result.price_per_kg,
        price_available=result.price_available,
        is_indicative_price=result.is_indicative_price,
        price_source=result.price_source,
        estimated_cost=result.estimated_cost,
        currency=result.currency,
        measurement_verification_status=result.measurement_verification_status,
        calibration_reference=result.calibration_reference,
        breakdown=result.breakdown,
        assumptions=result.assumptions,
        formula_summary=result.formula_summary,
        estimate_id=estimate_id,
    )
