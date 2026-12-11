"""Pydantic v2 schemas for PostGIS geospatial queries, heatmaps, and analytics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class GeoCoordinateSummary(BaseModel):
    """GPS coordinate pair with source and horizontal accuracy provenance."""

    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    gps_source: str = "none"
    gps_accuracy_m: float | None = Field(default=None, ge=0.0)
    gps_is_approximate: bool = False


class GeoPotholeItem(BaseModel):
    """Serialized pothole point record for map markers, nearby queries, and road corridors."""

    pothole_id: UUID
    inspection_id: UUID
    project_id: UUID | None = None
    road_id: UUID | None = None
    project_name: str | None = None
    road_name: str | None = None
    inspection_title: str | None = None
    label: str
    severity: str
    repair_status: str
    confidence_score: float | None = None
    latitude: float
    longitude: float
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
    gps_is_approximate: bool = False
    distance_m: float | None = None
    length_m: float | None = None
    width_m: float | None = None
    depth_m: float | None = None
    surface_area_m2: float | None = None
    volume_m3: float | None = None
    recommended_material_name: str | None = None
    total_mass_kg: float | None = None
    estimated_cost: float | None = None
    currency: str = "USD"
    inspection_date: datetime
    image_url: str | None = None
    annotated_image_url: str | None = None
    geometry_geojson: dict[str, Any] | None = None


class GeoPotholeListResponse(BaseModel):
    """Paginated geospatial potholes response with active filter metadata."""

    items: list[GeoPotholeItem]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)
    spatial_engine: Literal["postgis", "sqlite_haversine"] = "postgis"


class GeoInspectionMarkerItem(BaseModel):
    """Mapped inspection location pin summary."""

    inspection_id: UUID
    title: str
    road_id: UUID | None = None
    project_id: UUID | None = None
    road_name: str | None = None
    status: str
    capture_source: str
    latitude: float
    longitude: float
    gps_source: str = "none"
    gps_accuracy_m: float | None = None
    pothole_count: int = 0
    captured_at: datetime | None = None
    created_at: datetime


class GeoRoadCorridorItem(BaseModel):
    """Road corridor with LineString geometry and defect intensity summary."""

    road_id: UUID
    project_id: UUID | None = None
    project_name: str | None = None
    name: str
    road_code: str | None = None
    surface_type: str
    length_km: float | None = None
    lanes: int | None = None
    start_lat: float | None = None
    start_lng: float | None = None
    end_lat: float | None = None
    end_lng: float | None = None
    route_geojson: dict[str, Any] | None = None
    pothole_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    potholes_per_km: float | None = None


class GeoRoadListResponse(BaseModel):
    """Paginated road corridors response."""

    items: list[GeoRoadCorridorItem]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    spatial_engine: Literal["postgis", "sqlite_haversine"] = "postgis"


class GeoHeatmapPoint(BaseModel):
    """Aggregated coordinate intensity point for Leaflet heatmap visualization."""

    latitude: float
    longitude: float
    weight: float = Field(ge=0.0)
    count: int = Field(ge=1)
    max_severity: str = "medium"


class GeoHeatmapResponse(BaseModel):
    """Heatmap intensity payload."""

    points: list[GeoHeatmapPoint]
    total_mapped_potholes: int = Field(ge=0)
    spatial_engine: Literal["postgis", "sqlite_haversine"] = "postgis"


class GeoRoadDamageRankItem(BaseModel):
    """Road ranking entry for damage concentration analytics."""

    road_id: UUID | None = None
    road_name: str
    pothole_count: int
    critical_high_count: int
    total_mass_kg: float = 0.0
    length_km: float | None = None
    potholes_per_km: float | None = None


class GeoAreaDensityItem(BaseModel):
    """Geographical zone density cluster computed from real DB coordinates."""

    zone_label: str
    center_lat: float
    center_lng: float
    pothole_count: int
    critical_high_count: int


class GeoStatisticsResponse(BaseModel):
    """Live PostGIS/DB geospatial analytics summary (no hardcoded numbers)."""

    total_inspections: int = 0
    mapped_inspections: int = 0
    total_potholes: int = 0
    mapped_potholes: int = 0
    unmapped_potholes: int = 0
    inspection_coverage_pct: float = 0.0
    severity_distribution: dict[str, int] = Field(default_factory=dict)
    most_damaged_roads: list[GeoRoadDamageRankItem] = Field(default_factory=list)
    area_density: list[GeoAreaDensityItem] = Field(default_factory=list)
    mapped_total_mass_kg: float = 0.0
    mapped_total_cost: float = 0.0
    inspection_markers: list[GeoInspectionMarkerItem] = Field(default_factory=list)
    spatial_engine: Literal["postgis", "sqlite_haversine"] = "postgis"


class GeoLocationInspectionEntry(BaseModel):
    """Historical inspection snapshot at a specific geographical location."""

    inspection_id: UUID
    title: str
    road_name: str | None = None
    status: str
    captured_at: datetime | None = None
    created_at: datetime
    distance_m: float
    latitude: float
    longitude: float
    pothole_count: int = 0
    open_potholes: int = 0
    repaired_potholes: int = 0
    critical_high_count: int = 0
    total_volume_m3: float = 0.0
    total_mass_kg: float = 0.0


class GeoInspectionHistoryResponse(BaseModel):
    """Chronological condition comparison for nearby historical inspections."""

    center_lat: float
    center_lng: float
    radius_m: float
    total_inspections: int = 0
    entries: list[GeoLocationInspectionEntry] = Field(default_factory=list)
    condition_trend: Literal[
        "insufficient_data", "worsening", "improving", "stable"
    ] = "insufficient_data"
    pothole_delta: int = 0
    spatial_engine: Literal["postgis", "sqlite_haversine"] = "postgis"
