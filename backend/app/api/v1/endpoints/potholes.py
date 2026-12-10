"""Pothole CRUD and enriched defect log endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db_session
from app.core.exceptions import NotFoundError
from app.models.inspection import Inspection
from app.models.pothole import Pothole
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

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
    repair_status: str = Field(default="open", max_length=32)
    notes: str | None = None


class PotholeUpdateRequest(BaseModel):
    """Payload to update a logged pothole's repair status or notes."""

    repair_status: str | None = Field(default=None, max_length=32)
    severity: str | None = Field(default=None, max_length=32)
    notes: str | None = None


def _serialize_pothole(p: Pothole) -> dict[str, Any]:
    data = orm_to_dict(p)
    data["image_url"] = (
        f"/api/v1/inspections/images/{p.image_id}/content"
        if p.image_id is not None
        else None
    )
    data["road_name"] = (
        (p.inspection.road_name_snapshot or p.inspection.title)
        if p.inspection is not None
        else None
    )

    latest_meas = None
    if p.measurements:
        ordered_m = sorted(p.measurements, key=lambda m: m.created_at, reverse=True)
        latest_meas = orm_to_dict(ordered_m[0])
    data["latest_measurement"] = latest_meas

    latest_est = None
    if p.estimates:
        ordered_e = sorted(p.estimates, key=lambda e: e.created_at, reverse=True)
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
    if db.get(Inspection, payload.inspection_id) is None:
        raise NotFoundError(f"Inspection {payload.inspection_id} was not found.")

    pothole = Pothole(
        inspection_id=payload.inspection_id,
        image_id=payload.image_id,
        road_id=payload.road_id,
        label=payload.label,
        severity=payload.severity,
        confidence_score=payload.confidence_score,
        detection_source=payload.detection_source,
        latitude=payload.latitude,
        longitude=payload.longitude,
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
