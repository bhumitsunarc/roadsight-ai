"""Pothole CRUD and enriched defect log endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db_session, get_estimation_engine
from app.api.v1.endpoints.materials import load_db_material_specs
from app.core.constants import DEFAULT_CURRENCY
from app.core.exceptions import NotFoundError
from app.models.estimate import Estimate
from app.models.inspection import Inspection
from app.models.material import Material
from app.models.measurement import Measurement
from app.models.pothole import Pothole
from app.models.report import Report
from app.schemas.common import IDResponse, ListResponse, orm_to_dict
from app.services.estimation import (
    MaterialEstimationEngine,
    convert_length_to_meters,
)
from app.services.estimation.recommender import (
    RepairUrgency,
    RoadSurfaceType,
    SurfaceCondition,
    TrafficLevel,
    WeatherCondition,
)
from app.services.estimation.units import LengthUnit
from app.services.estimation.workflow import evaluate_measurement_and_materials
from app.services.geospatial import (
    derive_pothole_gps,
    make_postgis_point_expr,
    point_geojson,
)

router = APIRouter(prefix="/potholes", tags=["Potholes"])


class PotholeCreateRequest(BaseModel):
    """Payload to log a pothole record linked to an inspection."""

    inspection_id: uuid.UUID
    image_id: uuid.UUID | None = None
    road_id: uuid.UUID | None = None
    label: str = Field(default="pothole", min_length=1, max_length=64)
    severity: str = Field(default="medium", max_length=32)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    detection_source: str = Field(default="manual", max_length=64)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    gps_source: str | None = Field(default=None, max_length=48)
    gps_accuracy_m: float | None = Field(default=None, ge=0.0)
    repair_status: str = Field(default="open", max_length=32)
    notes: str | None = None


class PotholeUpdateRequest(BaseModel):
    """Payload to update a logged pothole's repair status or notes."""

    repair_status: str | None = Field(default=None, max_length=32)
    severity: str | None = Field(default=None, max_length=32)
    notes: str | None = None


class PotholeVerifyMeasurementRequest(BaseModel):
    """Payload to supply verified manual measurements and recalculate repair quantities."""

    length: float = Field(gt=0)
    width: float = Field(gt=0)
    depth: float = Field(gt=0)
    dimension_unit: LengthUnit = "m"
    depth_unit: LengthUnit | None = None
    shape_mode: Literal["bowl_paraboloid", "elliptical", "rectangular"] = "elliptical"
    surface_condition: SurfaceCondition = "dry"
    road_surface_type: RoadSurfaceType = "asphalt"
    traffic_level: TrafficLevel = "medium"
    repair_urgency: RepairUrgency = "permanent"
    weather_condition: WeatherCondition = "dry_warm"
    base_layer_damaged: bool = False
    preferred_material_code: str | None = None
    calibration_reference: str = Field(
        default="Field tape / straightedge verification", max_length=200
    )
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)


def _serialize_pothole(p: Pothole) -> dict[str, Any]:
    data = orm_to_dict(p)
    data["image_url"] = (
        f"/api/v1/inspections/images/{p.image_id}/content"
        if p.image_id is not None
        else None
    )
    data["annotated_image_url"] = (
        f"/api/v1/inspections/images/{p.image_id}/annotated"
        if p.image_id is not None and p.image is not None and p.image.annotated_storage_key
        else None
    )
    data["road_name"] = (
        (p.inspection.road_name_snapshot or p.inspection.title)
        if p.inspection is not None
        else None
    )

    latest_meas = None
    if p.measurements:
        ordered_m = sorted(
            p.measurements,
            key=lambda m: m.created_at.replace(tzinfo=None) if m.created_at else datetime.min,
            reverse=True,
        )
        latest_meas = orm_to_dict(ordered_m[0])
    data["latest_measurement"] = latest_meas

    latest_est = None
    if p.estimates:
        ordered_e = sorted(
            p.estimates,
            key=lambda e: e.created_at.replace(tzinfo=None) if e.created_at else datetime.min,
            reverse=True,
        )
        est = ordered_e[0]
        latest_est = orm_to_dict(est)
        # Convert Decimal fields cleanly to floats for JSON serialization
        if latest_est.get("price_per_kg") is not None:
            latest_est["price_per_kg"] = float(latest_est["price_per_kg"])
        if latest_est.get("estimated_cost") is not None:
            latest_est["estimated_cost"] = float(latest_est["estimated_cost"])
    data["latest_estimate"] = latest_est
    return data


@router.get(
    "",
    response_model=ListResponse,
    summary="List potholes with image URL, AI measurements, and material estimate",
)
def list_potholes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    severity: str | None = Query(default=None, max_length=32),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List potholes with optional severity filter, measurements, estimates, and pagination."""
    query = select(Pothole).options(
        selectinload(Pothole.inspection),
        selectinload(Pothole.image),
        selectinload(Pothole.measurements),
        selectinload(Pothole.estimates),
    )
    if severity is not None and severity.strip():
        query = query.where(Pothole.severity == severity.strip())

    count_query = select(Pothole)
    if severity is not None and severity.strip():
        count_query = count_query.where(Pothole.severity == severity.strip())

    total = db.scalar(select(func.count()).select_from(count_query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Pothole.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[_serialize_pothole(p) for p in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new pothole record",
)
def create_pothole(
    payload: PotholeCreateRequest,
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new pothole record."""
    inspection = db.get(Inspection, payload.inspection_id)
    if inspection is None:
        raise NotFoundError(f"Inspection {payload.inspection_id} was not found.")

    lat, lng, gps_src, gps_acc, gps_approx = derive_pothole_gps(
        pothole_lat=payload.latitude,
        pothole_lng=payload.longitude,
        pothole_source=payload.gps_source,
        pothole_accuracy_m=payload.gps_accuracy_m,
        inspection_lat=inspection.latitude,
        inspection_lng=inspection.longitude,
        inspection_accuracy_m=inspection.gps_accuracy_m,
    )

    pothole = Pothole(
        inspection_id=payload.inspection_id,
        image_id=payload.image_id,
        road_id=payload.road_id or inspection.road_id,
        label=payload.label,
        severity=payload.severity,
        confidence_score=payload.confidence_score,
        detection_source=payload.detection_source,
        latitude=lat,
        longitude=lng,
        gps_source=gps_src,
        gps_accuracy_m=gps_acc,
        gps_is_approximate=gps_approx,
        geometry_geojson=point_geojson(lat, lng) if lat is not None and lng is not None else None,
        geom=make_postgis_point_expr(db, lat, lng) if lat is not None and lng is not None else None,
        repair_status=payload.repair_status,
        notes=payload.notes,
    )
    db.add(pothole)
    db.commit()
    db.refresh(pothole)
    return IDResponse(id=str(pothole.id))


@router.patch(
    "/{pothole_id}",
    response_model=IDResponse,
    summary="Update a pothole's repair status or notes",
)
def update_pothole(
    pothole_id: uuid.UUID,
    payload: PotholeUpdateRequest,
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Update repair status, severity, or notes for a logged pothole."""
    pothole = db.get(Pothole, pothole_id)
    if pothole is None:
        raise NotFoundError(f"Pothole {pothole_id} was not found.")
    if payload.repair_status is not None:
        pothole.repair_status = payload.repair_status
    if payload.severity is not None:
        pothole.severity = payload.severity
    if payload.notes is not None:
        pothole.notes = payload.notes
    db.commit()
    db.refresh(pothole)
    return IDResponse(id=str(pothole.id))


@router.delete(
    "/{pothole_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a logged pothole record",
)
def delete_pothole(
    pothole_id: uuid.UUID,
    db: Session = Depends(get_db_session),
) -> None:
    """Delete a pothole record."""
    pothole = db.get(Pothole, pothole_id)
    if pothole is None:
        raise NotFoundError(f"Pothole {pothole_id} was not found.")
    db.delete(pothole)
    db.commit()


@router.patch(
    "/{pothole_id}/measurement",
    summary="Verify pothole measurements and recalculate materials & report",
)
def verify_pothole_measurement(
    pothole_id: uuid.UUID,
    payload: PotholeVerifyMeasurementRequest,
    db: Session = Depends(get_db_session),
    engine: MaterialEstimationEngine = Depends(get_estimation_engine),
) -> dict[str, Any]:
    """Recalculate volume, rule-based materials, and linked report from verified dimensions."""
    pothole = db.scalar(
        select(Pothole)
        .options(selectinload(Pothole.inspection))
        .where(Pothole.id == pothole_id)
    )
    if pothole is None:
        raise NotFoundError(f"Pothole {pothole_id} was not found.")

    length_m = convert_length_to_meters(payload.length, payload.dimension_unit, field_name="length")
    width_m = convert_length_to_meters(payload.width, payload.dimension_unit, field_name="width")
    depth_m = convert_length_to_meters(
        payload.depth, payload.depth_unit or payload.dimension_unit, field_name="depth"
    )

    currency = payload.currency.strip().upper()[:3] or DEFAULT_CURRENCY
    db_specs = load_db_material_specs(db, currency=currency)

    bundle = evaluate_measurement_and_materials(
        length_m=length_m,
        width_m=width_m,
        depth_m=depth_m,
        shape_mode=payload.shape_mode,
        measurement_source="manual",
        verification_status="physically_verified",
        calibration_status="calibrated",
        calibration_method="manual_field_verification",
        calibration_reference=payload.calibration_reference,
        is_manually_verified=True,
        measurement_confidence=0.95,
        surface_condition=payload.surface_condition,
        road_surface_type=payload.road_surface_type,
        traffic_level=payload.traffic_level,
        repair_urgency=payload.repair_urgency,
        base_layer_damaged=payload.base_layer_damaged,
        weather_condition=payload.weather_condition,
        preferred_material_code=payload.preferred_material_code,
        currency=currency,
        db_specs=db_specs,
        estimation_engine=engine,
    )

    measurement_row = Measurement(
        pothole_id=pothole.id,
        length_m=bundle.length_m,
        width_m=bundle.width_m,
        depth_m=bundle.depth_m,
        surface_area_m2=bundle.surface_area_m2,
        volume_m3=bundle.volume_m3,
        methodology=bundle.shape_mode,
        measurement_source="manual",
        verification_status="physically_verified",
        calibration_status="calibrated",
        calibration_method="manual_field_verification",
        calibration_reference=payload.calibration_reference,
        is_manually_verified=True,
        confidence_score=bundle.measurement_confidence,
        assumptions_json=bundle.assumptions,
    )
    db.add(measurement_row)
    db.flush()

    plan = bundle.plan
    primary_line = plan.materials[0]
    material_orm = db.scalar(select(Material).where(Material.code == primary_line.material_code))

    materials_dump = [m.model_dump() for m in plan.materials]
    estimate_row = Estimate(
        inspection_id=pothole.inspection_id,
        pothole_id=pothole.id,
        measurement_id=measurement_row.id,
        material_id=material_orm.id if material_orm is not None else None,
        material_code=primary_line.material_code,
        material_name=primary_line.material_name,
        volume_m3=bundle.volume_m3,
        compacted_density_kg_m3=primary_line.compacted_density_kg_m3,
        compaction_allowance_pct=primary_line.compaction_allowance_pct,
        wastage_allowance_pct=primary_line.wastage_allowance_pct,
        applicable_allowance_factor=primary_line.applicable_allowance_factor,
        mass_kg=primary_line.mass_kg,
        price_per_kg=Decimal(str(primary_line.price_per_kg)),
        estimated_cost=Decimal(str(primary_line.estimated_cost)),
        currency=primary_line.currency,
        verification_status="physically_verified",
        breakdown_json={
            "recommended_method": plan.recommended_method,
            "materials": materials_dump,
            "excluded_materials": plan.excluded_materials,
            "recommendation_reasons": plan.reasons,
            "total_mass_kg": plan.total_mass_kg,
            "total_estimated_cost": plan.total_estimated_cost,
            "warnings": bundle.warnings,
            "deterministic_engine": True,
        },
        assumptions_json=bundle.assumptions,
    )
    db.add(estimate_row)

    # Keep linked inspection Report synchronized with verified measurements
    reports = db.scalars(
        select(Report).where(Report.inspection_id == pothole.inspection_id)
    ).all()
    for rep in reports:
        existing_totals = dict(rep.totals_json or {})
        existing_totals.update(
            {
                "measurement_confidence": bundle.measurement_confidence,
                "recommended_method": plan.recommended_method,
                "recommendation_reasons": plan.reasons,
                "excluded_materials": plan.excluded_materials,
                "assumptions": bundle.assumptions,
                "warnings": bundle.warnings,
                "measurements": {
                    "length_m": measurement_row.length_m,
                    "width_m": measurement_row.width_m,
                    "depth_m": measurement_row.depth_m,
                    "surface_area_m2": bundle.surface_area_m2,
                    "volume_m3": measurement_row.volume_m3,
                    "shape_mode": bundle.shape_mode,
                    "measurement_source": "manual",
                    "verification_status": "physically_verified",
                    "calibration_status": "calibrated",
                    "calibration_method": "manual_field_verification",
                    "calibration_reference": payload.calibration_reference,
                    "is_manually_verified": True,
                    "measurement_confidence": bundle.measurement_confidence,
                    "volume_formula": bundle.volume_formula,
                },
                "materials": materials_dump,
                "total_volume_m3": measurement_row.volume_m3,
                "total_mass_kg": plan.total_mass_kg,
                "total_cost_usd": plan.total_estimated_cost,
                "currency": currency,
            }
        )
        rep.totals_json = existing_totals

    db.commit()
    loaded = db.scalar(
        select(Pothole)
        .options(
            selectinload(Pothole.inspection),
            selectinload(Pothole.measurements),
            selectinload(Pothole.estimates),
        )
        .where(Pothole.id == pothole.id)
    )
    assert loaded is not None
    return _serialize_pothole(loaded)
