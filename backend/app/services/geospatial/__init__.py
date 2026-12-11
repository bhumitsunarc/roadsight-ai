"""Geospatial PostGIS queries, EXIF GPS parsing, and spatial analytics package."""

from app.services.geospatial.service import (
    GeospatialService,
    derive_pothole_gps,
    enforce_project_ownership_filter,
    extract_gps_from_image_bytes,
    haversine_distance_m,
    make_postgis_linestring_expr,
    make_postgis_point_expr,
    parse_bbox_param,
    point_geojson,
    resolve_inspection_gps,
    sync_road_geometry,
    validate_coordinates,
)

__all__ = [
    "GeospatialService",
    "derive_pothole_gps",
    "enforce_project_ownership_filter",
    "extract_gps_from_image_bytes",
    "haversine_distance_m",
    "make_postgis_linestring_expr",
    "make_postgis_point_expr",
    "parse_bbox_param",
    "point_geojson",
    "resolve_inspection_gps",
    "sync_road_geometry",
    "validate_coordinates",
]
