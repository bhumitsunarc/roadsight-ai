"""Measurement CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.core.exceptions import NotFoundError
from app.models.measurement import Measurement
from app.models.pothole import Pothole
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

router = APIRouter(prefix="/measurements", tags=["Measurements"])


class MeasurementCreateRequest(BaseModel):
    """Payload to record a pothole dimensional measurement."""

    pothole_id: uuid.UUID
    length_m: float = Field(gt=0)
    width_m: float = Field(gt=0)
    depth_m: float = Field(gt=0)
    volume_m3: float | None = Field(default=None, gt=0)
    surface_area_m2: float | None = Field(default=None, gt=0)
    methodology: str = Field(default="rectangular_prism", max_length=64)
    verification_status: str = Field(default="estimated", max_length=32)
    calibration_status: str = Field(default="uncalibrated", max_length=32)
    calibration_reference: str | None = Field(default=None, max_length=200)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    pixel_gsd_mm: float | None = Field(default=None, gt=0)


@router.get(
    "",
    response_model=ListResponse,
    summary="List measurements with pagination",
)
def list_measurements(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    pothole_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List measurements with optional pothole filter and pagination."""
    query = select(Measurement)
    if pothole_id is not None:
        query = query.where(Measurement.pothole_id == pothole_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Measurement.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(m) for m in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new measurement record",
)
def create_measurement(
    payload: MeasurementCreateRequest,
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new measurement record."""
    if db.get(Pothole, payload.pothole_id) is None:
        raise NotFoundError(f"Pothole {payload.pothole_id} was not found.")

    volume_m3 = (
        payload.volume_m3
        if payload.volume_m3 is not None
        else payload.length_m * payload.width_m * payload.depth_m
    )
    surface_area_m2 = (
        payload.surface_area_m2
        if payload.surface_area_m2 is not None
        else payload.length_m * payload.width_m
    )

    measurement = Measurement(
        pothole_id=payload.pothole_id,
        length_m=payload.length_m,
        width_m=payload.width_m,
        depth_m=payload.depth_m,
        surface_area_m2=surface_area_m2,
        volume_m3=volume_m3,
        methodology=payload.methodology,
        verification_status=payload.verification_status,
        calibration_status=payload.calibration_status,
        calibration_reference=payload.calibration_reference,
        confidence_score=payload.confidence_score,
        pixel_gsd_mm=payload.pixel_gsd_mm,
    )
    db.add(measurement)
    db.commit()
    db.refresh(measurement)
    return IDResponse(id=str(measurement.id))
