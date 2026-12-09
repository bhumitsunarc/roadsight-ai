"""Measurement CRUD endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.measurement import Measurement
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/measurements", tags=["Measurements"])


@router.get(
    "",
    response_model=ListResponse,
    summary="List measurements with pagination",
)
def list_measurements(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    pothole_id: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List measurements with optional pothole filter and pagination."""
    query = select(Measurement)
    if pothole_id is not None and pothole_id.strip():
        query = query.where(Measurement.pothole_id == pothole_id)

    total = db.scalar(query.with_only_columns(func.count(Measurement.id))) or 0
    rows = db.scalars(
        query.order_by(Measurement.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [m.model_dump() for m in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new measurement record",
)
def create_measurement(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new measurement record."""
    measurement = Measurement()
    db.add(measurement)
    db.commit()
    db.refresh(measurement)
    return IDResponse(id=str(measurement.id))