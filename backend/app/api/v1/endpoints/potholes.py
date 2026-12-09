"""Pothole CRUD endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db_session
from app.models.pothole import Pothole
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/potholes", tags=["Potholes"])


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
        query = query.where(Pothole.severity == severity)

    total = db.scalar(query.with_only_columns(func.count(Pothole.id))) or 0
    rows = db.scalars(
        query.order_by(Pothole.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [p.model_dump() for p in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new pothole record",
)
def create_pothole(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new pothole record."""
    pothole = Pothole(
        severity="medium",
        detection_source="manual",
        repair_status="open",
    )
    db.add(pothole)
    db.commit()
    db.refresh(pothole)
    return IDResponse(id=str(pothole.id))