"""PostGIS geospatial queries, GPS validation, EXIF resolution, and spatial analytics."""

from __future__ import annotations

import io
import json
import math
import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Select, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.auth import AuthenticatedActor, assert_project_access
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.models.inspection import Inspection
from app.models.pothole import Pothole
from app.models.project import Project
from app.models.road import Road
from app.schemas.geospatial import (
    GeoAreaDensityItem,
    GeoHeatmapPoint,
    GeoHeatmapResponse,
    GeoInspectionHistoryResponse,
    GeoInspectionMarkerItem,
    GeoLocationInspectionEntry,
    GeoPotholeItem,
    GeoPotholeListResponse,
    GeoRoadCorridorItem,
    GeoRoadDamageRankItem,
    GeoRoadListResponse,
    GeoStatisticsResponse,
)
from app.services.cv.preprocessing import _extract_safe_exif

SEVERITY_WEIGHTS: dict[str, float] = {
    "critical": 4.0,
    "high": 3.0,
    "medium": 2.0,
    "low": 1.0,
}

SEVERITY_ORDER: dict[str, int] = {
    "critical": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
}


def validate_coordinates(
    latitude: float | None,
    longitude: float | None,
    accuracy_m: float | None = None,
) -> tuple[float | None, float | None, float | None]:
    """Validate WGS84 coordinate pair and optional accuracy, rejecting partial/NaN input."""
    if (latitude is None) != (longitude is None):
        raise BadRequestError(
            "Both latitude and longitude must be provided together.",
            details={"latitude": latitude, "longitude": longitude},
        )
    if accuracy_m is not None and (not math.isfinite(accuracy_m) or accuracy_m < 0.0):
        raise BadRequestError(
            "gps_accuracy_m must be a non-negative finite number.",
            details={"gps_accuracy_m": accuracy_m},
        )
    if latitude is None or longitude is None:
        return None, None, round(accuracy_m, 2) if accuracy_m is not None else None

    if not math.isfinite(latitude) or not math.isfinite(longitude):
        raise BadRequestError(
            "Latitude and longitude must be finite numbers.",
            details={"latitude": latitude, "longitude": longitude},
        )
    if latitude < -90.0 or latitude > 90.0:
        raise BadRequestError(
            f"Latitude {latitude} is out of valid WGS84 range [-90, 90].",
            details={"latitude": latitude},
        )
    if longitude < -180.0 or longitude > 180.0:
        raise BadRequestError(
            f"Longitude {longitude} is out of valid WGS84 range [-180, 180].",
            details={"longitude": longitude},
        )
    return (
        round(float(latitude), 7),
        round(float(longitude), 7),
        round(float(accuracy_m), 2) if accuracy_m is not None else None,
    )


def parse_bbox_param(bbox: str | None) -> tuple[float, float, float, float] | None:
    """Parse 'min_lng,min_lat,max_lng,max_lat' viewport filter safely."""
    if not bbox or not bbox.strip():
        return None
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise BadRequestError(
            "bbox must have 4 comma-separated values: min_lng,min_lat,max_lng,max_lat.",
            details={"bbox": bbox},
        )
    try:
        min_lng, min_lat, max_lng, max_lat = (float(p) for p in parts)
    except ValueError as exc:
        raise BadRequestError("bbox values must be valid floats.", details={"bbox": bbox}) from exc

    validate_coordinates(min_lat, min_lng)
    validate_coordinates(max_lat, max_lng)
    if min_lng >= max_lng or min_lat >= max_lat:
        raise BadRequestError(
            "bbox must satisfy min_lng < max_lng and min_lat < max_lat.",
            details={"bbox": bbox},
        )
    return min_lng, min_lat, max_lng, max_lat


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle WGS84 metre distance used ONLY when SQLite fallback dialect runs tests."""
    earth_radius_m = 6_371_008.8
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(dlambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return earth_radius_m * c


def point_geojson(latitude: float, longitude: float) -> dict[str, Any]:
    """Return RFC 7946 GeoJSON Point for WGS84 coordinates."""
    return {
        "type": "Point",
        "coordinates": [round(float(longitude), 7), round(float(latitude), 7)],
    }


def make_postgis_point_expr(db: Session, latitude: float, longitude: float) -> Any:
    """Build PostGIS geometry(Point, 4326) expression on PostgreSQL or WKT on SQLite."""
    validate_coordinates(latitude, longitude)
    if _is_postgresql(db):
        return func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326)
    return f"POINT({longitude} {latitude})"


def make_postgis_linestring_expr(
    db: Session,
    coordinates: list[list[float]],
) -> Any:
    """Build PostGIS geometry(LineString, 4326) expression on PostgreSQL or WKT on SQLite."""
    if len(coordinates) < 2:
        raise BadRequestError("Road LineString geometry requires at least 2 coordinate pairs.")
    for pair in coordinates:
        if len(pair) < 2:
            raise BadRequestError("Each LineString coordinate must contain [lng, lat].")
        validate_coordinates(float(pair[1]), float(pair[0]))

    if _is_postgresql(db):
        geojson_str = json.dumps({"type": "LineString", "coordinates": coordinates})
        return func.ST_SetSRID(func.ST_GeomFromGeoJSON(geojson_str), 4326)
    coord_wkt = ", ".join(f"{float(c[0])} {float(c[1])}" for c in coordinates)
    return f"LINESTRING({coord_wkt})"


def sync_road_geometry(db: Session, road: Road) -> None:
    """Ensure Road.route_geojson and Road.route_geom stay synchronized cleanly."""
    coords: list[list[float]] | None = None
    if isinstance(road.route_geojson, dict) and road.route_geojson.get("type") == "LineString":
        raw_coords = road.route_geojson.get("coordinates")
        if isinstance(raw_coords, list) and len(raw_coords) >= 2:
            coords = [[float(c[0]), float(c[1])] for c in raw_coords]
    elif (
        road.start_lat is not None
        and road.start_lng is not None
        and road.end_lat is not None
        and road.end_lng is not None
        and (road.start_lat != road.end_lat or road.start_lng != road.end_lng)
    ):
        coords = [
            [float(road.start_lng), float(road.start_lat)],
            [float(road.end_lng), float(road.end_lat)],
        ]
        road.route_geojson = {"type": "LineString", "coordinates": coords}

    if coords is not None:
        road.route_geom = make_postgis_linestring_expr(db, coords)


def extract_gps_from_image_bytes(image_bytes: bytes) -> dict[str, Any]:
    """Extract safe EXIF GPS metadata directly from image bytes without requiring CV models."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as img:
            return _extract_safe_exif(img)
    except Exception:
        return {}


def resolve_inspection_gps(
    *,
    latitude: float | None,
    longitude: float | None,
    gps_source: str | None = None,
    gps_accuracy_m: float | None = None,
    exif_metadata: dict[str, Any] | None = None,
) -> tuple[float | None, float | None, str, float | None]:
    """Resolve authoritative inspection GPS coordinates from explicit input or EXIF metadata."""
    lat, lng, acc = validate_coordinates(latitude, longitude, gps_accuracy_m)
    if lat is not None and lng is not None:
        clean_src = (gps_source or "manual").strip().lower()[:32] or "manual"
        allowed = {"exif", "device_gps", "manual", "video_telemetry", "road_segment"}
        if clean_src not in allowed:
            clean_src = "manual"
        return lat, lng, clean_src, acc

    if isinstance(exif_metadata, dict):
        ex_lat = exif_metadata.get("gps_latitude")
        ex_lng = exif_metadata.get("gps_longitude")
        ex_acc = exif_metadata.get("gps_accuracy_m")
        if isinstance(ex_lat, (int, float)) and isinstance(ex_lng, (int, float)):
            v_lat, v_lng, v_acc = validate_coordinates(
                float(ex_lat),
                float(ex_lng),
                float(ex_acc) if isinstance(ex_acc, (int, float)) else None,
            )
            if v_lat is not None and v_lng is not None:
                return v_lat, v_lng, "exif", v_acc

    return None, None, "none", None


def derive_pothole_gps(
    *,
    pothole_lat: float | None,
    pothole_lng: float | None,
    pothole_source: str | None,
    pothole_accuracy_m: float | None,
    inspection_lat: float | None,
    inspection_lng: float | None,
    inspection_accuracy_m: float | None,
) -> tuple[float | None, float | None, str, float | None, bool]:
    """Derive pothole GPS provenance cleanly without fabricating exact coordinates.

    If a pothole only inherits its parent inspection's GPS location, explicitly mark
    ``gps_source='inherited_from_inspection'`` and ``gps_is_approximate=True``.
    """
    lat, lng, acc = validate_coordinates(pothole_lat, pothole_lng, pothole_accuracy_m)
    if lat is not None and lng is not None:
        src = (pothole_source or "manual").strip().lower()[:48] or "manual"
        approx = src == "inherited_from_inspection"
        return lat, lng, src, acc, approx

    if inspection_lat is not None and inspection_lng is not None:
        return (
            round(float(inspection_lat), 7),
            round(float(inspection_lng), 7),
            "inherited_from_inspection",
            round(float(inspection_accuracy_m), 2)
            if inspection_accuracy_m is not None
            else None,
            True,
        )

    return None, None, "none", None, False


def _is_postgresql(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def _apply_actor_scope_to_pothole_query(
    stmt: Select[Any],
    actor: AuthenticatedActor,
) -> Select[Any]:
    if actor.is_admin:
        return stmt
    if actor.user_id is None:
        return stmt.where(
            Inspection.created_by_id.is_(None),
            or_(Inspection.project_id.is_(None), Project.owner_id.is_(None)),
        )
    return stmt.where(
        or_(
            Inspection.created_by_id == actor.user_id,
            Project.owner_id == actor.user_id,
            (Inspection.created_by_id.is_(None) & Project.owner_id.is_(None)),
        )
    )


def _apply_actor_scope_to_inspection_query(
    stmt: Select[Any],
    actor: AuthenticatedActor,
) -> Select[Any]:
    if actor.is_admin:
        return stmt
    if actor.user_id is None:
        return stmt.where(
            Inspection.created_by_id.is_(None),
            or_(Inspection.project_id.is_(None), Project.owner_id.is_(None)),
        )
    return stmt.where(
        or_(
            Inspection.created_by_id == actor.user_id,
            Project.owner_id == actor.user_id,
            (Inspection.created_by_id.is_(None) & Project.owner_id.is_(None)),
        )
    )


def _apply_actor_scope_to_road_query(
    stmt: Select[Any],
    actor: AuthenticatedActor,
) -> Select[Any]:
    if actor.is_admin:
        return stmt
    if actor.user_id is None:
        return stmt.where(or_(Road.project_id.is_(None), Project.owner_id.is_(None)))
    return stmt.where(
        or_(
            Road.project_id.is_(None),
            Project.owner_id == actor.user_id,
            Project.owner_id.is_(None),
        )
    )


def _serialize_geo_pothole(
    p: Pothole,
    *,
    distance_m: float | None = None,
) -> GeoPotholeItem:
    assert p.latitude is not None and p.longitude is not None
    latest_meas = None
    if p.measurements:
        ordered_m = sorted(
            p.measurements,
            key=lambda m: m.created_at.replace(tzinfo=None) if m.created_at else datetime.min,
            reverse=True,
        )
        latest_meas = ordered_m[0]

    latest_est = None
    if p.estimates:
        ordered_e = sorted(
            p.estimates,
            key=lambda e: e.created_at.replace(tzinfo=None) if e.created_at else datetime.min,
            reverse=True,
        )
        latest_est = ordered_e[0]

    est_mass = latest_est.mass_kg if latest_est else None
    est_cost = float(latest_est.estimated_cost) if latest_est else None
    est_mat = latest_est.material_name if latest_est else None
    if latest_est and isinstance(latest_est.breakdown_json, dict):
        if isinstance(latest_est.breakdown_json.get("total_mass_kg"), (int, float)):
            est_mass = float(latest_est.breakdown_json["total_mass_kg"])
        if isinstance(latest_est.breakdown_json.get("total_estimated_cost"), (int, float)):
            est_cost = float(latest_est.breakdown_json["total_estimated_cost"])

    road_name = (
        p.road.name
        if p.road is not None
        else (
            p.inspection.road_name_snapshot or p.inspection.title
            if p.inspection is not None
            else None
        )
    )
    proj = p.inspection.project if p.inspection is not None else None
    inspection_date = (
        p.inspection.captured_at or p.inspection.created_at
        if p.inspection is not None
        else p.created_at
    )

    return GeoPotholeItem(
        pothole_id=p.id,
        inspection_id=p.inspection_id,
        project_id=p.inspection.project_id if p.inspection else None,
        road_id=p.road_id or (p.inspection.road_id if p.inspection else None),
        project_name=proj.name if proj is not None else None,
        road_name=road_name,
        inspection_title=p.inspection.title if p.inspection else None,
        label=p.label,
        severity=p.severity,
        repair_status=p.repair_status,
        confidence_score=p.confidence_score,
        latitude=float(p.latitude),
        longitude=float(p.longitude),
        gps_source=p.gps_source,
        gps_accuracy_m=p.gps_accuracy_m,
        gps_is_approximate=bool(p.gps_is_approximate),
        distance_m=round(distance_m, 2) if distance_m is not None else None,
        length_m=latest_meas.length_m if latest_meas else None,
        width_m=latest_meas.width_m if latest_meas else None,
        depth_m=latest_meas.depth_m if latest_meas else None,
        surface_area_m2=latest_meas.surface_area_m2 if latest_meas else None,
        volume_m3=latest_meas.volume_m3 if latest_meas else None,
        recommended_material_name=est_mat,
        total_mass_kg=round(est_mass, 2) if est_mass is not None else None,
        estimated_cost=round(est_cost, 2) if est_cost is not None else None,
        currency=latest_est.currency if latest_est else "USD",
        inspection_date=inspection_date,
        image_url=f"/api/v1/inspections/images/{p.image_id}/content" if p.image_id else None,
        annotated_image_url=(
            f"/api/v1/inspections/images/{p.image_id}/annotated"
            if p.image_id and p.image and p.image.annotated_storage_key
            else None
        ),
        geometry_geojson=p.geometry_geojson or point_geojson(p.latitude, p.longitude),
    )


class GeospatialService:
    """Reusable spatial query and analytics service backed by PostGIS on PostgreSQL."""

    def _base_pothole_query(self, actor: AuthenticatedActor) -> Select[Any]:
        stmt = (
            select(Pothole)
            .join(Inspection, Pothole.inspection_id == Inspection.id)
            .outerjoin(Project, Inspection.project_id == Project.id)
            .options(
                selectinload(Pothole.inspection).selectinload(Inspection.project),
                selectinload(Pothole.road),
                selectinload(Pothole.image),
                selectinload(Pothole.measurements),
                selectinload(Pothole.estimates),
            )
            .where(Pothole.latitude.is_not(None), Pothole.longitude.is_not(None))
        )
        return _apply_actor_scope_to_pothole_query(stmt, actor)

    def _apply_common_filters(
        self,
        stmt: Select[Any],
        db: Session,
        *,
        project_id: uuid.UUID | None = None,
        road_id: uuid.UUID | None = None,
        severity: str | None = None,
        repair_status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        bbox_coords: tuple[float, float, float, float] | None = None,
    ) -> Select[Any]:
        if project_id is not None:
            stmt = stmt.where(Inspection.project_id == project_id)
        if road_id is not None:
            stmt = stmt.where(or_(Pothole.road_id == road_id, Inspection.road_id == road_id))
        if severity:
            stmt = stmt.where(Pothole.severity == severity.strip().lower())
        if repair_status:
            stmt = stmt.where(Pothole.repair_status == repair_status.strip().lower())
        if date_from is not None:
            stmt = stmt.where(Pothole.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(Pothole.created_at <= date_to)
        if bbox_coords is not None:
            min_lng, min_lat, max_lng, max_lat = bbox_coords
            if _is_postgresql(db):
                stmt = stmt.where(
                    Pothole.geom.op("&&")(
                        func.ST_MakeEnvelope(min_lng, min_lat, max_lng, max_lat, 4326)
                    )
                )
            else:
                stmt = stmt.where(
                    Pothole.longitude >= min_lng,
                    Pothole.longitude <= max_lng,
                    Pothole.latitude >= min_lat,
                    Pothole.latitude <= max_lat,
                )
        return stmt

    def list_mapped_potholes(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        page: int = 1,
        page_size: int = 50,
        project_id: uuid.UUID | None = None,
        road_id: uuid.UUID | None = None,
        severity: str | None = None,
        repair_status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        bbox: str | None = None,
    ) -> GeoPotholeListResponse:
        assert_project_access(db, actor, project_id)
        bbox_coords = parse_bbox_param(bbox)
        stmt = self._apply_common_filters(
            self._base_pothole_query(actor),
            db,
            project_id=project_id,
            road_id=road_id,
            severity=severity,
            repair_status=repair_status,
            date_from=date_from,
            date_to=date_to,
            bbox_coords=bbox_coords,
        )
        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = db.scalars(
            stmt.order_by(Pothole.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return GeoPotholeListResponse(
            items=[_serialize_geo_pothole(p) for p in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            spatial_engine="postgis" if _is_postgresql(db) else "sqlite_haversine",
        )

    def find_nearby_potholes(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        latitude: float,
        longitude: float,
        radius_m: float = 1000.0,
        page: int = 1,
        page_size: int = 50,
        severity: str | None = None,
        project_id: uuid.UUID | None = None,
    ) -> GeoPotholeListResponse:
        lat, lng, _ = validate_coordinates(latitude, longitude)
        assert lat is not None and lng is not None
        assert_project_access(db, actor, project_id)

        is_pg = _is_postgresql(db)
        if is_pg:
            ref_geog = cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), Geography)
            p_geog = cast(Pothole.geom, Geography)
            dist_col = func.ST_Distance(p_geog, ref_geog).label("distance_m")
            stmt = (
                select(Pothole, dist_col)
                .join(Inspection, Pothole.inspection_id == Inspection.id)
                .outerjoin(Project, Inspection.project_id == Project.id)
                .options(
                    selectinload(Pothole.inspection).selectinload(Inspection.project),
                    selectinload(Pothole.road),
                    selectinload(Pothole.image),
                    selectinload(Pothole.measurements),
                    selectinload(Pothole.estimates),
                )
                .where(Pothole.geom.is_not(None), func.ST_DWithin(p_geog, ref_geog, radius_m))
            )
            stmt = _apply_actor_scope_to_pothole_query(stmt, actor)
            stmt = self._apply_common_filters(
                stmt, db, project_id=project_id, severity=severity
            )
            total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            results = db.execute(
                stmt.order_by(dist_col.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            items = [
                _serialize_geo_pothole(row[0], distance_m=float(row[1])) for row in results
            ]
        else:
            stmt = self._apply_common_filters(
                self._base_pothole_query(actor),
                db,
                project_id=project_id,
                severity=severity,
            )
            candidates = db.scalars(stmt).all()
            with_dist: list[tuple[Pothole, float]] = []
            for p in candidates:
                assert p.latitude is not None and p.longitude is not None
                d = haversine_distance_m(lat, lng, p.latitude, p.longitude)
                if d <= radius_m:
                    with_dist.append((p, d))
            with_dist.sort(key=lambda pair: pair[1])
            total = len(with_dist)
            sliced = with_dist[(page - 1) * page_size : page * page_size]
            items = [_serialize_geo_pothole(p, distance_m=d) for p, d in sliced]

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return GeoPotholeListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            spatial_engine="postgis" if is_pg else "sqlite_haversine",
        )

    def list_geospatial_roads(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        project_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> GeoRoadListResponse:
        assert_project_access(db, actor, project_id)
        is_pg = _is_postgresql(db)
        stmt = (
            select(Road)
            .outerjoin(Project, Road.project_id == Project.id)
            .options(selectinload(Road.project))
        )
        stmt = _apply_actor_scope_to_road_query(stmt, actor)
        if project_id is not None:
            stmt = stmt.where(Road.project_id == project_id)

        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        roads = db.scalars(
            stmt.order_by(Road.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()

        items: list[GeoRoadCorridorItem] = []
        for road in roads:
            potholes = db.scalars(
                select(Pothole)
                .join(Inspection, Pothole.inspection_id == Inspection.id)
                .where(or_(Pothole.road_id == road.id, Inspection.road_id == road.id))
            ).all()
            sev_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
            for p in potholes:
                key = p.severity.lower()
                if key in sev_counts:
                    sev_counts[key] += 1

            computed_len = road.length_km
            if computed_len is None and is_pg and road.route_geom is not None:
                length_m = db.scalar(
                    select(func.ST_Length(cast(Road.route_geom, Geography))).where(
                        Road.id == road.id
                    )
                )
                if length_m is not None and float(length_m) > 0:
                    computed_len = round(float(length_m) / 1000.0, 3)
            elif (
                computed_len is None
                and road.start_lat is not None
                and road.start_lng is not None
                and road.end_lat is not None
                and road.end_lng is not None
            ):
                computed_len = round(
                    haversine_distance_m(
                        road.start_lat, road.start_lng, road.end_lat, road.end_lng
                    )
                    / 1000.0,
                    3,
                )

            geojson = road.route_geojson
            if (
                geojson is None
                and road.start_lat is not None
                and road.start_lng is not None
                and road.end_lat is not None
                and road.end_lng is not None
            ):
                geojson = {
                    "type": "LineString",
                    "coordinates": [
                        [road.start_lng, road.start_lat],
                        [road.end_lng, road.end_lat],
                    ],
                }

            p_count = len(potholes)
            density = (
                round(p_count / computed_len, 2)
                if computed_len is not None and computed_len > 0
                else None
            )
            items.append(
                GeoRoadCorridorItem(
                    road_id=road.id,
                    project_id=road.project_id,
                    project_name=road.project.name if road.project else None,
                    name=road.name,
                    road_code=road.road_code,
                    surface_type=road.surface_type,
                    length_km=computed_len,
                    lanes=road.lanes,
                    start_lat=road.start_lat,
                    start_lng=road.start_lng,
                    end_lat=road.end_lat,
                    end_lng=road.end_lng,
                    route_geojson=geojson,
                    pothole_count=p_count,
                    critical_count=sev_counts["critical"],
                    high_count=sev_counts["high"],
                    medium_count=sev_counts["medium"],
                    low_count=sev_counts["low"],
                    potholes_per_km=density,
                )
            )

        return GeoRoadListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            spatial_engine="postgis" if is_pg else "sqlite_haversine",
        )

    def get_road_potholes(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        road_id: uuid.UUID,
        corridor_m: float = 50.0,
        severity: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> GeoPotholeListResponse:
        road = db.scalar(
            select(Road).options(selectinload(Road.project)).where(Road.id == road_id)
        )
        if road is None:
            raise NotFoundError(
                f"Road '{road_id}' was not found.", details={"road_id": str(road_id)}
            )
        assert_project_access(db, actor, road.project_id)

        is_pg = _is_postgresql(db)
        if is_pg and road.route_geom is not None:
            road_geog = (
                select(cast(Road.route_geom, Geography))
                .where(Road.id == road_id)
                .scalar_subquery()
            )
            dist_col = func.ST_Distance(cast(Pothole.geom, Geography), road_geog).label(
                "distance_m"
            )
            stmt = (
                select(Pothole, dist_col)
                .join(Inspection, Pothole.inspection_id == Inspection.id)
                .outerjoin(Project, Inspection.project_id == Project.id)
                .options(
                    selectinload(Pothole.inspection).selectinload(Inspection.project),
                    selectinload(Pothole.road),
                    selectinload(Pothole.image),
                    selectinload(Pothole.measurements),
                    selectinload(Pothole.estimates),
                )
                .where(
                    Pothole.latitude.is_not(None),
                    Pothole.longitude.is_not(None),
                    or_(
                        Pothole.road_id == road_id,
                        Inspection.road_id == road_id,
                        func.ST_DWithin(cast(Pothole.geom, Geography), road_geog, corridor_m),
                    ),
                )
            )
            stmt = _apply_actor_scope_to_pothole_query(stmt, actor)
            if severity:
                stmt = stmt.where(Pothole.severity == severity.strip().lower())
            total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            results = db.execute(
                stmt.order_by(Pothole.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            items = [
                _serialize_geo_pothole(
                    row[0], distance_m=float(row[1]) if row[1] is not None else None
                )
                for row in results
            ]
        else:
            stmt = self._apply_common_filters(
                self._base_pothole_query(actor),
                db,
                road_id=road_id,
                severity=severity,
            )
            total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = db.scalars(
                stmt.order_by(Pothole.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            items = [_serialize_geo_pothole(p) for p in rows]

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return GeoPotholeListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            spatial_engine="postgis" if is_pg else "sqlite_haversine",
        )

    def get_heatmap_points(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        project_id: uuid.UUID | None = None,
        road_id: uuid.UUID | None = None,
        severity: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        bbox: str | None = None,
        precision: int = 4,
    ) -> GeoHeatmapResponse:
        assert_project_access(db, actor, project_id)
        bbox_coords = parse_bbox_param(bbox)
        stmt = self._apply_common_filters(
            self._base_pothole_query(actor),
            db,
            project_id=project_id,
            road_id=road_id,
            severity=severity,
            date_from=date_from,
            date_to=date_to,
            bbox_coords=bbox_coords,
        )
        rows = db.scalars(stmt.order_by(Pothole.created_at.desc()).limit(2000)).all()

        buckets: dict[tuple[float, float], dict[str, Any]] = {}
        for p in rows:
            assert p.latitude is not None and p.longitude is not None
            key = (round(float(p.latitude), precision), round(float(p.longitude), precision))
            sev = p.severity.lower()
            weight = SEVERITY_WEIGHTS.get(sev, 1.5)
            entry = buckets.get(key)
            if entry is None:
                buckets[key] = {
                    "latitude": key[0],
                    "longitude": key[1],
                    "weight": weight,
                    "count": 1,
                    "max_severity": sev,
                }
            else:
                entry["weight"] = round(entry["weight"] + weight, 2)
                entry["count"] += 1
                if SEVERITY_ORDER.get(sev, 0) > SEVERITY_ORDER.get(entry["max_severity"], 0):
                    entry["max_severity"] = sev

        points = [GeoHeatmapPoint(**val) for val in buckets.values()]
        return GeoHeatmapResponse(
            points=points,
            total_mapped_potholes=len(rows),
            spatial_engine="postgis" if _is_postgresql(db) else "sqlite_haversine",
        )

    def get_geospatial_statistics(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        project_id: uuid.UUID | None = None,
        road_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> GeoStatisticsResponse:
        assert_project_access(db, actor, project_id)
        is_pg = _is_postgresql(db)

        insp_stmt = (
            select(Inspection)
            .outerjoin(Project, Inspection.project_id == Project.id)
            .options(selectinload(Inspection.potholes))
        )
        insp_stmt = _apply_actor_scope_to_inspection_query(insp_stmt, actor)
        if project_id is not None:
            insp_stmt = insp_stmt.where(Inspection.project_id == project_id)
        if road_id is not None:
            insp_stmt = insp_stmt.where(Inspection.road_id == road_id)
        if date_from is not None:
            insp_stmt = insp_stmt.where(Inspection.created_at >= date_from)
        if date_to is not None:
            insp_stmt = insp_stmt.where(Inspection.created_at <= date_to)

        inspections = db.scalars(insp_stmt.order_by(Inspection.created_at.desc())).all()
        mapped_inspections = [
            i for i in inspections if i.latitude is not None and i.longitude is not None
        ]

        all_p_stmt = (
            select(Pothole)
            .join(Inspection, Pothole.inspection_id == Inspection.id)
            .outerjoin(Project, Inspection.project_id == Project.id)
            .options(
                selectinload(Pothole.inspection),
                selectinload(Pothole.road),
                selectinload(Pothole.estimates),
            )
        )
        all_p_stmt = _apply_actor_scope_to_pothole_query(all_p_stmt, actor)
        all_p_stmt = self._apply_common_filters(
            all_p_stmt,
            db,
            project_id=project_id,
            road_id=road_id,
            date_from=date_from,
            date_to=date_to,
        )
        all_potholes = db.scalars(all_p_stmt).all()
        mapped_potholes = [
            p for p in all_potholes if p.latitude is not None and p.longitude is not None
        ]

        sev_dist = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        road_agg: dict[str, dict[str, Any]] = {}
        zone_agg: dict[tuple[float, float], dict[str, Any]] = {}
        mapped_mass = 0.0
        mapped_cost = 0.0

        for p in all_potholes:
            sev = p.severity.lower()
            if sev in sev_dist:
                sev_dist[sev] += 1

            r_name = (
                p.road.name
                if p.road is not None
                else (
                    p.inspection.road_name_snapshot or p.inspection.title
                    if p.inspection is not None
                    else "Unspecified Road"
                )
            )
            r_key = str(p.road_id) if p.road_id else f"name:{r_name}"
            r_entry = road_agg.get(r_key)
            if r_entry is None:
                r_entry = {
                    "road_id": p.road_id,
                    "road_name": r_name,
                    "pothole_count": 0,
                    "critical_high_count": 0,
                    "total_mass_kg": 0.0,
                    "length_km": p.road.length_km if p.road is not None else None,
                }
                road_agg[r_key] = r_entry
            r_entry["pothole_count"] += 1
            if sev in {"critical", "high"}:
                r_entry["critical_high_count"] += 1

            latest_est = None
            if p.estimates:
                ordered_e = sorted(
                    p.estimates,
                    key=lambda e: e.created_at.replace(tzinfo=None)
                    if e.created_at
                    else datetime.min,
                    reverse=True,
                )
                latest_est = ordered_e[0]
            p_mass = 0.0
            p_cost = 0.0
            if latest_est:
                p_mass = float(latest_est.mass_kg)
                p_cost = float(latest_est.estimated_cost)
                if isinstance(latest_est.breakdown_json, dict):
                    if isinstance(latest_est.breakdown_json.get("total_mass_kg"), (int, float)):
                        p_mass = float(latest_est.breakdown_json["total_mass_kg"])
                    if isinstance(
                        latest_est.breakdown_json.get("total_estimated_cost"), (int, float)
                    ):
                        p_cost = float(latest_est.breakdown_json["total_estimated_cost"])
            r_entry["total_mass_kg"] += p_mass

            if p.latitude is not None and p.longitude is not None:
                mapped_mass += p_mass
                mapped_cost += p_cost
                z_key = (round(float(p.latitude), 2), round(float(p.longitude), 2))
                z_entry = zone_agg.get(z_key)
                if z_entry is None:
                    z_entry = {
                        "zone_label": f"{z_key[0]:.2f}, {z_key[1]:.2f}",
                        "center_lat": z_key[0],
                        "center_lng": z_key[1],
                        "pothole_count": 0,
                        "critical_high_count": 0,
                    }
                    zone_agg[z_key] = z_entry
                z_entry["pothole_count"] += 1
                if sev in {"critical", "high"}:
                    z_entry["critical_high_count"] += 1

        ranked_roads = sorted(
            road_agg.values(),
            key=lambda x: (x["critical_high_count"], x["pothole_count"]),
            reverse=True,
        )[:10]
        most_damaged_roads = [
            GeoRoadDamageRankItem(
                road_id=r["road_id"],
                road_name=r["road_name"],
                pothole_count=r["pothole_count"],
                critical_high_count=r["critical_high_count"],
                total_mass_kg=round(r["total_mass_kg"], 2),
                length_km=r["length_km"],
                potholes_per_km=(
                    round(r["pothole_count"] / r["length_km"], 2)
                    if r["length_km"] is not None and r["length_km"] > 0
                    else None
                ),
            )
            for r in ranked_roads
        ]

        area_density = [
            GeoAreaDensityItem(**z)
            for z in sorted(zone_agg.values(), key=lambda x: x["pothole_count"], reverse=True)[:10]
        ]

        coverage_pct = (
            round((len(mapped_inspections) / len(inspections)) * 100.0, 1)
            if inspections
            else 0.0
        )
        inspection_markers = [
            GeoInspectionMarkerItem(
                inspection_id=insp.id,
                title=insp.title,
                road_id=insp.road_id,
                project_id=insp.project_id,
                road_name=insp.road_name_snapshot,
                status=insp.status,
                capture_source=insp.capture_source,
                latitude=float(insp.latitude),
                longitude=float(insp.longitude),
                gps_source=insp.gps_source,
                gps_accuracy_m=insp.gps_accuracy_m,
                pothole_count=len(insp.potholes),
                captured_at=insp.captured_at,
                created_at=insp.created_at,
            )
            for insp in mapped_inspections[:100]
            if insp.latitude is not None and insp.longitude is not None
        ]

        return GeoStatisticsResponse(
            total_inspections=len(inspections),
            mapped_inspections=len(mapped_inspections),
            total_potholes=len(all_potholes),
            mapped_potholes=len(mapped_potholes),
            unmapped_potholes=len(all_potholes) - len(mapped_potholes),
            inspection_coverage_pct=coverage_pct,
            severity_distribution=sev_dist,
            most_damaged_roads=most_damaged_roads,
            area_density=area_density,
            mapped_total_mass_kg=round(mapped_mass, 2),
            mapped_total_cost=round(mapped_cost, 2),
            inspection_markers=inspection_markers,
            spatial_engine="postgis" if is_pg else "sqlite_haversine",
        )

    def get_inspection_history_at_location(
        self,
        db: Session,
        actor: AuthenticatedActor,
        *,
        latitude: float,
        longitude: float,
        radius_m: float = 250.0,
        limit: int = 25,
    ) -> GeoInspectionHistoryResponse:
        lat, lng, _ = validate_coordinates(latitude, longitude)
        assert lat is not None and lng is not None
        is_pg = _is_postgresql(db)

        if is_pg:
            ref_geog = cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), Geography)
            i_geog = cast(Inspection.geom, Geography)
            dist_col = func.ST_Distance(i_geog, ref_geog).label("distance_m")
            stmt = (
                select(Inspection, dist_col)
                .outerjoin(Project, Inspection.project_id == Project.id)
                .options(
                    selectinload(Inspection.potholes).selectinload(Pothole.measurements),
                    selectinload(Inspection.potholes).selectinload(Pothole.estimates),
                )
                .where(Inspection.geom.is_not(None), func.ST_DWithin(i_geog, ref_geog, radius_m))
            )
            stmt = _apply_actor_scope_to_inspection_query(stmt, actor)
            rows = db.execute(
                stmt.order_by(Inspection.created_at.asc()).limit(limit)
            ).all()
            matched: list[tuple[Inspection, float]] = [
                (r[0], float(r[1])) for r in rows
            ]
        else:
            stmt = (
                select(Inspection)
                .outerjoin(Project, Inspection.project_id == Project.id)
                .options(
                    selectinload(Inspection.potholes).selectinload(Pothole.measurements),
                    selectinload(Inspection.potholes).selectinload(Pothole.estimates),
                )
                .where(Inspection.latitude.is_not(None), Inspection.longitude.is_not(None))
            )
            stmt = _apply_actor_scope_to_inspection_query(stmt, actor)
            candidates = db.scalars(stmt.order_by(Inspection.created_at.asc())).all()
            matched = []
            for insp in candidates:
                assert insp.latitude is not None and insp.longitude is not None
                d = haversine_distance_m(lat, lng, insp.latitude, insp.longitude)
                if d <= radius_m:
                    matched.append((insp, d))
            matched = matched[:limit]

        entries: list[GeoLocationInspectionEntry] = []
        for insp, dist_m in matched:
            assert insp.latitude is not None and insp.longitude is not None
            open_cnt = sum(1 for p in insp.potholes if p.repair_status != "repaired")
            repaired_cnt = sum(1 for p in insp.potholes if p.repair_status == "repaired")
            crit_high = sum(
                1 for p in insp.potholes if p.severity.lower() in {"critical", "high"}
            )
            vol_sum = 0.0
            mass_sum = 0.0
            for p in insp.potholes:
                if p.measurements:
                    latest_m = sorted(
                        p.measurements,
                        key=lambda m: m.created_at.replace(tzinfo=None)
                        if m.created_at
                        else datetime.min,
                        reverse=True,
                    )[0]
                    vol_sum += float(latest_m.volume_m3)
                if p.estimates:
                    latest_e = sorted(
                        p.estimates,
                        key=lambda e: e.created_at.replace(tzinfo=None)
                        if e.created_at
                        else datetime.min,
                        reverse=True,
                    )[0]
                    if (
                        isinstance(latest_e.breakdown_json, dict)
                        and isinstance(latest_e.breakdown_json.get("total_mass_kg"), (int, float))
                    ):
                        mass_sum += float(latest_e.breakdown_json["total_mass_kg"])
                    else:
                        mass_sum += float(latest_e.mass_kg)

            entries.append(
                GeoLocationInspectionEntry(
                    inspection_id=insp.id,
                    title=insp.title,
                    road_name=insp.road_name_snapshot,
                    status=insp.status,
                    captured_at=insp.captured_at,
                    created_at=insp.created_at,
                    distance_m=round(dist_m, 2),
                    latitude=float(insp.latitude),
                    longitude=float(insp.longitude),
                    pothole_count=len(insp.potholes),
                    open_potholes=open_cnt,
                    repaired_potholes=repaired_cnt,
                    critical_high_count=crit_high,
                    total_volume_m3=round(vol_sum, 5),
                    total_mass_kg=round(mass_sum, 2),
                )
            )

        trend: Any = "insufficient_data"
        delta = 0
        if len(entries) >= 2:
            delta = entries[-1].open_potholes - entries[0].open_potholes
            if delta > 0:
                trend = "worsening"
            elif delta < 0:
                trend = "improving"
            else:
                trend = "stable"

        return GeoInspectionHistoryResponse(
            center_lat=lat,
            center_lng=lng,
            radius_m=radius_m,
            total_inspections=len(entries),
            entries=entries,
            condition_trend=trend,
            pothole_delta=delta,
            spatial_engine="postgis" if is_pg else "sqlite_haversine",
        )


def enforce_project_ownership_filter(
    db: Session,
    actor: AuthenticatedActor,
    project_id: uuid.UUID | None,
) -> None:
    """Explicit helper verifying project exists and actor can access it."""
    if project_id is None:
        return
    proj = db.get(Project, project_id)
    if proj is None:
        raise NotFoundError(
            f"Project '{project_id}' was not found.",
            details={"project_id": str(project_id)},
        )
    if (
        proj.owner_id is not None
        and not actor.is_admin
        and (actor.user_id is None or proj.owner_id != actor.user_id)
    ):
        raise ForbiddenError(
            "You do not have permission to access this project.",
            details={"project_id": str(project_id)},
        )
