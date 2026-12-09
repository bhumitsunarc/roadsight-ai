"""Road CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.core.exceptions import NotFoundError
from app.models.project import Project
from app.models.road import Road
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

router = APIRouter(prefix="/roads", tags=["Roads"])


class RoadCreateRequest(BaseModel):
    """Payload to create a monitored road corridor."""

    project_id: uuid.UUID | None = None
    name: str = Field(default="New Road", min_length=1, max_length=200)
    road_code: str | None = Field(default=None, max_length=64)
    surface_type: str = Field(default="asphalt", max_length=64)
    length_km: float | None = Field(default=None, gt=0)
    lanes: int | None = Field(default=None, ge=1)
    start_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    start_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    end_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    end_lng: float | None = Field(default=None, ge=-180.0, le=180.0)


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
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Road.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new road record",
)
def create_road(
    payload: RoadCreateRequest = Body(default_factory=RoadCreateRequest),
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new road record."""
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise NotFoundError(f"Project {payload.project_id} was not found.")

    road = Road(
        project_id=payload.project_id,
        name=payload.name,
        road_code=payload.road_code,
        surface_type=payload.surface_type,
        length_km=payload.length_km,
        lanes=payload.lanes,
        start_lat=payload.start_lat,
        start_lng=payload.start_lng,
        end_lat=payload.end_lat,
        end_lng=payload.end_lng,
    )
    db.add(road)
    db.commit()
    db.refresh(road)
    return IDResponse(id=str(road.id))
