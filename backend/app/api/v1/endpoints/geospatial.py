"""Geospatial PostGIS endpoints for mapped potholes, proximity, corridors, heatmaps, and stats."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, get_geospatial_service
from app.core.auth import AuthenticatedActor, require_authenticated_actor
from app.schemas.geospatial import (
    GeoHeatmapResponse,
    GeoInspectionHistoryResponse,
    GeoPotholeListResponse,
    GeoRoadListResponse,
    GeoStatisticsResponse,
)
from app.services.geospatial import GeospatialService

router = APIRouter(prefix="/geospatial", tags=["Geospatial"])


@router.get(
    "/potholes",
    response_model=GeoPotholeListResponse,
    summary="List mapped potholes with spatial bbox, project, road, severity, and date filters",
)
def list_geospatial_potholes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    project_id: uuid.UUID | None = Query(default=None),
    road_id: uuid.UUID | None = Query(default=None),
    severity: str | None = Query(default=None, max_length=32),
    repair_status: str | None = Query(default=None, max_length=32),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    bbox: str | None = Query(
        default=None,
        description="Viewport bounds as min_lng,min_lat,max_lng,max_lat (SRID 4326)",
    ),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoPotholeListResponse:
    """Return paginated potholes matching valid WGS84 coordinates and filters."""
    return geo.list_mapped_potholes(
        db,
        actor,
        page=page,
        page_size=page_size,
        project_id=project_id,
        road_id=road_id,
        severity=severity,
        repair_status=repair_status,
        date_from=date_from,
        date_to=date_to,
        bbox=bbox,
    )


@router.get(
    "/nearby",
    response_model=GeoPotholeListResponse,
    summary="Find potholes within a metre radius using PostGIS geography",
)
def find_nearby_potholes(
    lat: float = Query(ge=-90.0, le=90.0),
    lng: float = Query(ge=-180.0, le=180.0),
    radius_m: float = Query(default=1000.0, gt=0.0, le=100_000.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    severity: str | None = Query(default=None, max_length=32),
    project_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoPotholeListResponse:
    """Find potholes within `radius_m` metres ordered nearest-first."""
    return geo.find_nearby_potholes(
        db,
        actor,
        latitude=lat,
        longitude=lng,
        radius_m=radius_m,
        page=page,
        page_size=page_size,
        severity=severity,
        project_id=project_id,
    )


@router.get(
    "/roads",
    response_model=GeoRoadListResponse,
    summary="List road corridors with LineString GeoJSON geometry and damage counts",
)
def list_geospatial_roads(
    project_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoRoadListResponse:
    """Return monitored roads with spatial LineString geometry and defect density stats."""
    return geo.list_geospatial_roads(
        db,
        actor,
        project_id=project_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/road/{road_id}/potholes",
    response_model=GeoPotholeListResponse,
    summary="List potholes along a road corridor or within corridor buffer distance",
)
def get_road_potholes(
    road_id: uuid.UUID,
    corridor_m: float = Query(default=50.0, gt=0.0, le=5_000.0),
    severity: str | None = Query(default=None, max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoPotholeListResponse:
    """Return potholes linked to a road or within `corridor_m` of its LineString."""
    return geo.get_road_potholes(
        db,
        actor,
        road_id=road_id,
        corridor_m=corridor_m,
        severity=severity,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/heatmap",
    response_model=GeoHeatmapResponse,
    summary="Get severity-weighted spatial intensity points for heatmap rendering",
)
def get_geospatial_heatmap(
    project_id: uuid.UUID | None = Query(default=None),
    road_id: uuid.UUID | None = Query(default=None),
    severity: str | None = Query(default=None, max_length=32),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    bbox: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoHeatmapResponse:
    """Return aggregated weighted heatmap coordinates from real mapped potholes."""
    return geo.get_heatmap_points(
        db,
        actor,
        project_id=project_id,
        road_id=road_id,
        severity=severity,
        date_from=date_from,
        date_to=date_to,
        bbox=bbox,
    )


@router.get(
    "/statistics",
    response_model=GeoStatisticsResponse,
    summary="Get geospatial analytics: coverage, severity distribution, and top damaged roads",
)
def get_geospatial_statistics(
    project_id: uuid.UUID | None = Query(default=None),
    road_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoStatisticsResponse:
    """Return geospatial statistics computed from database inspection and pothole records."""
    return geo.get_geospatial_statistics(
        db,
        actor,
        project_id=project_id,
        road_id=road_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/inspection-history",
    response_model=GeoInspectionHistoryResponse,
    summary="Compare historical inspections chronologically around a GPS coordinate",
)
def get_inspection_history_at_location(
    lat: float = Query(ge=-90.0, le=90.0),
    lng: float = Query(ge=-180.0, le=180.0),
    radius_m: float = Query(default=250.0, gt=0.0, le=10_000.0),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_authenticated_actor),
    geo: GeospatialService = Depends(get_geospatial_service),
) -> GeoInspectionHistoryResponse:
    """Compare historical inspections within `radius_m` metres at the same location."""
    return geo.get_inspection_history_at_location(
        db,
        actor,
        latitude=lat,
        longitude=lng,
        radius_m=radius_m,
        limit=limit,
    )
