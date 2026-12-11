"""Tests for PostGIS geospatial storage, EXIF GPS extraction, Clerk JWT auth, and spatial APIs."""

from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jwt
import numpy as np
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from PIL import ExifTags, Image
from PIL.TiffImagePlugin import IFDRational
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.api.deps import get_gemini_service, get_yolo_service
from app.core.auth import AuthenticatedActor, get_current_actor, verify_clerk_jwt
from app.core.config import Settings
from app.core.exceptions import BadRequestError, UnauthorizedError
from app.models import Inspection, Measurement, Pothole, Project, Road, User
from app.services.ai.vision import PotholeVisionOutput
from app.services.geospatial import GeospatialService, validate_coordinates


def _jpeg_with_exif_gps(
    lat_deg: int = 37,
    lat_min: int = 46,
    lat_sec: float = 29.64,
    lat_ref: str = "N",
    lng_deg: int = 122,
    lng_min: int = 25,
    lng_sec: float = 9.84,
    lng_ref: str = "W",
) -> bytes:
    """Create a real JPEG buffer containing a valid EXIF GPSInfo IFD."""
    arr = np.full((120, 160, 3), 85, dtype=np.uint8)
    arr[35:85, 50:115] = 30
    img = Image.fromarray(arr)
    exif = Image.Exif()
    gps_ifd = {
        1: lat_ref,
        2: (
            IFDRational(lat_deg, 1),
            IFDRational(lat_min, 1),
            IFDRational(int(round(lat_sec * 100)), 100),
        ),
        3: lng_ref,
        4: (
            IFDRational(lng_deg, 1),
            IFDRational(lng_min, 1),
            IFDRational(int(round(lng_sec * 100)), 100),
        ),
        11: IFDRational(12, 10),  # GPSDOP = 1.2 -> ~6.0m accuracy
    }
    exif[ExifTags.IFD.GPSInfo] = gps_ifd
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def _plain_png_bytes() -> bytes:
    arr = np.full((120, 160, 3), 85, dtype=np.uint8)
    arr[35:85, 50:115] = 28
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


class _FakeVision:
    model = "gemini-2.5-flash"

    def is_configured(self) -> bool:
        return True

    def analyze_image(self, *args: Any, **kwargs: Any) -> PotholeVisionOutput:
        _ = (args, kwargs)
        return PotholeVisionOutput(
            pothole_detected=True,
            damage_type="pothole",
            severity="high",
            confidence_score=0.88,
            estimated_length_m=0.70,
            estimated_width_m=0.50,
            estimated_depth_m=0.07,
            shape_mode="bowl_paraboloid",
            surface_condition_observed="dry",
            road_surface_observed="asphalt",
            base_layer_damage_visible=False,
            recommended_material_code="hot_mix_asphalt",
            condition_summary="Severe pothole detected in wheel path.",
            material_rationale="Dry asphalt conditions suit hot mix asphalt.",
            recommended_repair_steps=["Square edges", "Tack edges", "Compact HMA"],
        )


class _EmptyYOLO:
    names = {0: "pothole"}

    def predict(self, **_: Any) -> list[Any]:
        return [SimpleNamespace(names=self.names, boxes=None, masks=None)]


def test_coordinate_validation_rejects_invalid_and_partial_inputs() -> None:
    assert validate_coordinates(None, None) == (None, None, None)
    lat, lng, acc = validate_coordinates(37.7749123, -122.4194123, 8.5)
    assert lat == pytest.approx(37.7749123)
    assert lng == pytest.approx(-122.4194123)
    assert acc == pytest.approx(8.5)

    with pytest.raises(BadRequestError):
        validate_coordinates(37.7749, None)
    with pytest.raises(BadRequestError):
        validate_coordinates(91.5, -122.0)
    with pytest.raises(BadRequestError):
        validate_coordinates(37.0, -181.0)
    with pytest.raises(BadRequestError):
        validate_coordinates(float("nan"), 10.0)
    with pytest.raises(BadRequestError):
        validate_coordinates(37.0, -122.0, -5.0)


def test_alembic_upgrade_downgrade_0004_roundtrip_on_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_0004.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(cfg, "head")
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")
    insp = inspect(eng)
    pothole_cols = {c["name"] for c in insp.get_columns("potholes")}
    assert {"gps_source", "gps_accuracy_m", "gps_is_approximate", "geom"}.issubset(pothole_cols)

    command.downgrade(cfg, "0003_yolo_det_seg")
    insp_down = inspect(eng)
    pothole_cols_down = {c["name"] for c in insp_down.get_columns("potholes")}
    assert "gps_is_approximate" not in pothole_cols_down

    command.upgrade(cfg, "head")
    eng.dispose()


def test_exif_gps_extracted_and_missing_gps_never_invented(
    client: TestClient, db_session: Session
) -> None:
    from app.services.cv import YOLOPotholeService

    client.app.dependency_overrides[get_gemini_service] = lambda: _FakeVision()
    client.app.dependency_overrides[get_yolo_service] = lambda: YOLOPotholeService(
        yolo_model=_EmptyYOLO()
    )
    try:
        # 1. Image WITH EXIF GPS (San Francisco ~ 37.7749, -122.4194)
        exif_jpg = _jpeg_with_exif_gps()
        resp = client.post(
            "/api/v1/inspections/analyze-pothole",
            files={"file": ("sf_pothole.jpg", exif_jpg, "image/jpeg")},
            data={"road_name": "Market St"},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["gps_source"] == "exif"
        assert body["gps_latitude"] == pytest.approx(37.7749, abs=0.001)
        assert body["gps_longitude"] == pytest.approx(-122.4194, abs=0.001)
        assert body["gps_is_approximate"] is True

        pothole_row = db_session.get(Pothole, uuid.UUID(body["pothole_id"]))
        assert pothole_row is not None
        assert pothole_row.gps_source == "inherited_from_inspection"
        assert pothole_row.gps_is_approximate is True

        # 2. Image WITHOUT EXIF GPS and WITHOUT manual coords -> stays None
        resp_no_gps = client.post(
            "/api/v1/inspections/analyze-pothole",
            files={"file": ("plain_pothole.png", _plain_png_bytes(), "image/png")},
            data={"road_name": "Unmapped Road"},
        )
        assert resp_no_gps.status_code == 201
        body2 = resp_no_gps.json()
        assert body2["gps_latitude"] is None
        assert body2["gps_longitude"] is None
        assert body2["gps_source"] == "none"
    finally:
        client.app.dependency_overrides.clear()


def test_geospatial_endpoints_queries_filters_analytics_and_ownership(
    client: TestClient, db_session: Session
) -> None:
    owner_a = User(
        clerk_user_id="user_alpha", email="alpha@roadsight.test", full_name="Alpha", role="engineer"
    )
    owner_b = User(
        clerk_user_id="user_beta", email="beta@roadsight.test", full_name="Beta", role="engineer"
    )
    db_session.add_all([owner_a, owner_b])
    db_session.flush()

    proj_a = Project(name="Corridor A", code="CA-01", owner_id=owner_a.id)
    proj_b = Project(name="Corridor B", code="CB-01", owner_id=owner_b.id)
    db_session.add_all([proj_a, proj_b])
    db_session.flush()

    road_a = Road(
        project_id=proj_a.id,
        name="Market Street",
        road_code="MKT-1",
        start_lat=37.7740,
        start_lng=-122.4200,
        end_lat=37.7800,
        end_lng=-122.4100,
        length_km=1.2,
    )
    db_session.add(road_a)
    db_session.flush()

    # Older inspection + newer inspection at same location for history trend
    older_time = datetime.now(UTC) - timedelta(days=14)
    newer_time = datetime.now(UTC) - timedelta(days=1)

    insp_old = Inspection(
        project_id=proj_a.id,
        road_id=road_a.id,
        created_by_id=owner_a.id,
        title="Market Survey Day 1",
        road_name_snapshot="Market Street",
        status="completed",
        latitude=37.7750,
        longitude=-122.4190,
        gps_source="device_gps",
        gps_accuracy_m=4.5,
        created_at=older_time,
    )
    insp_new = Inspection(
        project_id=proj_a.id,
        road_id=road_a.id,
        created_by_id=owner_a.id,
        title="Market Survey Day 14",
        road_name_snapshot="Market Street",
        status="completed",
        latitude=37.7752,
        longitude=-122.4189,
        gps_source="device_gps",
        gps_accuracy_m=3.8,
        created_at=newer_time,
    )
    insp_other = Inspection(
        project_id=proj_b.id,
        created_by_id=owner_b.id,
        title="Beta Private Road",
        status="completed",
        latitude=34.0522,
        longitude=-118.2437,
        gps_source="manual",
    )
    db_session.add_all([insp_old, insp_new, insp_other])
    db_session.flush()

    p1 = Pothole(
        inspection_id=insp_old.id,
        road_id=road_a.id,
        label="pothole",
        severity="high",
        confidence_score=0.89,
        latitude=37.7750,
        longitude=-122.4190,
        gps_source="inherited_from_inspection",
        gps_is_approximate=True,
        repair_status="open",
        created_at=older_time,
    )
    p2 = Pothole(
        inspection_id=insp_new.id,
        road_id=road_a.id,
        label="pothole",
        severity="critical",
        confidence_score=0.94,
        latitude=37.7753,
        longitude=-122.4188,
        gps_source="inherited_from_inspection",
        gps_is_approximate=True,
        repair_status="open",
        created_at=newer_time,
    )
    p3 = Pothole(
        inspection_id=insp_new.id,
        road_id=road_a.id,
        label="pothole",
        severity="low",
        confidence_score=0.72,
        latitude=37.7754,
        longitude=-122.4187,
        gps_source="inherited_from_inspection",
        gps_is_approximate=True,
        repair_status="open",
        created_at=newer_time,
    )
    p_beta = Pothole(
        inspection_id=insp_other.id,
        label="pothole",
        severity="critical",
        latitude=34.0522,
        longitude=-118.2437,
        gps_source="manual",
        repair_status="open",
    )
    db_session.add_all([p1, p2, p3, p_beta])
    db_session.flush()
    db_session.add(
        Measurement(
            pothole_id=p2.id,
            length_m=0.8,
            width_m=0.6,
            depth_m=0.08,
            surface_area_m2=0.38,
            volume_m3=0.025,
            methodology="bowl_paraboloid",
        )
    )
    db_session.commit()

    # Impersonate Owner A
    client.app.dependency_overrides[get_current_actor] = lambda: AuthenticatedActor(
        user_id=owner_a.id,
        clerk_user_id=owner_a.clerk_user_id,
        email=owner_a.email,
        role="engineer",
        auth_mode="clerk_jwt",
    )
    try:
        # Must NOT see Owner B's pothole in LA
        res_all = client.get("/api/v1/geospatial/potholes?page=1&page_size=2")
        assert res_all.status_code == 200
        body_all = res_all.json()
        assert body_all["total"] == 3
        assert len(body_all["items"]) == 2

        # Must return 403 FORBIDDEN when querying Owner B's project explicitly
        res_forbidden = client.get(f"/api/v1/geospatial/potholes?project_id={proj_b.id}")
        assert res_forbidden.status_code == 403

        # Severity & bbox filters
        res_crit = client.get(
            "/api/v1/geospatial/potholes?severity=critical&bbox=-122.43,37.77,-122.40,37.79"
        )
        assert res_crit.status_code == 200
        assert res_crit.json()["total"] == 1
        assert res_crit.json()["items"][0]["severity"] == "critical"

        # Invalid bbox rejected cleanly
        res_bad_bbox = client.get("/api/v1/geospatial/potholes?bbox=10,20,5,30")
        assert res_bad_bbox.status_code == 400

        # Nearby query ordered by distance ascending
        res_nearby = client.get(
            "/api/v1/geospatial/nearby?lat=37.77525&lng=-122.41885&radius_m=500"
        )
        assert res_nearby.status_code == 200
        nearby_items = res_nearby.json()["items"]
        assert len(nearby_items) == 3
        assert nearby_items[0]["distance_m"] <= nearby_items[1]["distance_m"]

        # Roads + road potholes
        res_roads = client.get("/api/v1/geospatial/roads")
        assert res_roads.status_code == 200
        assert res_roads.json()["items"][0]["pothole_count"] == 3

        res_road_p = client.get(f"/api/v1/geospatial/road/{road_a.id}/potholes")
        assert res_road_p.status_code == 200
        assert res_road_p.json()["total"] == 3

        # Heatmap & statistics
        res_heat = client.get("/api/v1/geospatial/heatmap")
        assert res_heat.status_code == 200
        assert res_heat.json()["total_mapped_potholes"] == 3

        res_stats = client.get("/api/v1/geospatial/statistics")
        assert res_stats.status_code == 200
        stats = res_stats.json()
        assert stats["total_potholes"] == 3
        assert stats["mapped_potholes"] == 3
        assert stats["severity_distribution"]["critical"] == 1
        assert stats["most_damaged_roads"][0]["road_name"] == "Market Street"

        # Historical comparison at same GPS spot: went from 1 open -> 2 open => worsening
        res_hist = client.get(
            "/api/v1/geospatial/inspection-history?lat=37.7751&lng=-122.41895&radius_m=200"
        )
        assert res_hist.status_code == 200
        hist = res_hist.json()
        assert hist["total_inspections"] == 2
        assert hist["condition_trend"] == "worsening"
        assert hist["pothole_delta"] == 1
    finally:
        client.app.dependency_overrides.clear()


def test_clerk_jwt_verification_valid_and_rejected() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    settings = Settings(
        _env_file=None,
        CLERK_JWT_ISSUER="https://example.clerk.accounts.dev",
    )

    now = datetime.now(UTC)
    valid_token = jwt.encode(
        {
            "sub": "user_clerk_123",
            "email": "engineer@roadsight.ai",
            "iss": "https://example.clerk.accounts.dev",
            "iat": now,
            "exp": now + timedelta(minutes=10),
        },
        private_key,
        algorithm="RS256",
    )
    claims = verify_clerk_jwt(valid_token, settings, public_key_override=public_key)
    assert claims["sub"] == "user_clerk_123"

    expired_token = jwt.encode(
        {
            "sub": "user_clerk_123",
            "iss": "https://example.clerk.accounts.dev",
            "iat": now - timedelta(minutes=20),
            "exp": now - timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(UnauthorizedError):
        verify_clerk_jwt(expired_token, settings, public_key_override=public_key)


def test_live_postgresql_postgis_spatial_queries_when_available() -> None:
    """Execute real PostGIS ST_DWithin / ST_Distance / LineString queries on PostgreSQL."""
    pg_url = "postgresql+psycopg://postgres:postgres@localhost:5432/roadsight_dev"
    eng = create_engine(pg_url)
    try:
        with eng.connect() as conn:
            has_pg = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
            ).scalar()
    except Exception:
        pytest.skip("Local PostgreSQL roadsight_dev is not reachable in this environment.")

    if not has_pg:
        pytest.fail("PostGIS extension is not installed/enabled in PostgreSQL roadsight_dev.")

    geo = GeospatialService()
    with Session(eng) as session:
        # Wrap all writes inside a rolled-back savepoint/transaction so dev DB stays pristine
        trans = session.begin()
        try:
            insp = Inspection(
                title="PostGIS Test Survey",
                status="completed",
                latitude=37.7749,
                longitude=-122.4194,
                gps_source="device_gps",
                geom=text("ST_SetSRID(ST_MakePoint(-122.4194, 37.7749), 4326)"),
            )
            road = Road(
                name="PostGIS Market Corridor",
                start_lat=37.7745,
                start_lng=-122.4200,
                end_lat=37.7755,
                end_lng=-122.4185,
                route_geom=text(
                    "ST_SetSRID(ST_MakeLine(ST_MakePoint(-122.4200, 37.7745), "
                    "ST_MakePoint(-122.4185, 37.7755)), 4326)"
                ),
            )
            session.add_all([insp, road])
            session.flush()

            p_close = Pothole(
                inspection_id=insp.id,
                road_id=road.id,
                label="pothole",
                severity="critical",
                latitude=37.7750,
                longitude=-122.4192,
                gps_source="inherited_from_inspection",
                gps_is_approximate=True,
                geom=text("ST_SetSRID(ST_MakePoint(-122.4192, 37.7750), 4326)"),
            )
            p_far = Pothole(
                inspection_id=insp.id,
                label="pothole",
                severity="low",
                latitude=37.8044,
                longitude=-122.2712,
                gps_source="manual",
                geom=text("ST_SetSRID(ST_MakePoint(-122.2712, 37.8044), 4326)"),
            )
            session.add_all([p_close, p_far])
            session.flush()

            actor = AuthenticatedActor(auth_mode="preview")
            nearby = geo.find_nearby_potholes(
                session,
                actor,
                latitude=37.7749,
                longitude=-122.4194,
                radius_m=300.0,
            )
            assert nearby.spatial_engine == "postgis"
            assert any(item.pothole_id == p_close.id for item in nearby.items)
            assert all(item.pothole_id != p_far.id for item in nearby.items)
            close_item = next(i for i in nearby.items if i.pothole_id == p_close.id)
            assert close_item.distance_m is not None
            assert 10.0 <= close_item.distance_m <= 40.0

            corridor = geo.get_road_potholes(session, actor, road_id=road.id, corridor_m=50.0)
            assert corridor.spatial_engine == "postgis"
            assert any(item.pothole_id == p_close.id for item in corridor.items)
        finally:
            trans.rollback()
            eng.dispose()
