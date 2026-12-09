"""Road CRUD endpoints with PostGIS geometry support."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.road import Road
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/roads", tags=["Roads"])


@router.get(
    "",
    response_model=ListResponse,
    summary="List roads with pagination",
)
def list_roads(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List roads with pagination."""
    query = select(Road)
    total = db.scalar(query.with_only_columns(func.count(Road.id))) or 0
    rows = db.scalars(
        query.order_by(Road.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [r.model_dump() for r in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new road record",
)
def create_road(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new road record."""
    road = Road(name="New Road")
    db.add(road)
    db.commit()
    db.refresh(road)
    return IDResponse(id=str(road.id))