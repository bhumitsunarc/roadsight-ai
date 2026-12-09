"""Pothole CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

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


@router.get(
    "",
    response_model=ListResponse,
    summary="List potholes with pagination",
)
def list_potholes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    severity: str | None = Query(default=None, max_length=32),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List potholes with optional severity filter and pagination."""
    query = select(Pothole)
    if severity is not None and severity.strip():
        query = query.where(Pothole.severity == severity.strip())

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Pothole.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(p) for p in rows],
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
