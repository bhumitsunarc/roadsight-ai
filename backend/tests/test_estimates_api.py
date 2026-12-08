"""Black-box API tests for POST /api/v1/estimates/calculate."""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Estimate, Inspection, Pothole


def test_calculate_estimate_rectangular_elliptical_and_pixel_grid(
    client: TestClient,
) -> None:
    rect_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 100.0,
            "width": 50.0,
            "depth": 10.0,
            "dimension_unit": "cm",
            "shape_mode": "rectangular",
            "material_code": "hot_mix_asphalt",
            "persist": False,
        },
    )
    assert rect_resp.status_code == 200
    rect = rect_resp.json()
    assert rect["estimate_id"] is None
    assert rect["normalized_dimensions_m"] == {
        "length_m": 1.0,
        "width_m": 0.5,
        "depth_m": 0.1,
    }
    assert rect["volume_m3"] == pytest.approx(0.05)
    assert rect["base_mass_kg"] == pytest.approx(117.5)
    assert rect["mass_kg"] == pytest.approx(117.5 * 1.155)
    assert rect["measurement_verification_status"] == "estimated"
    assert rect["breakdown"]["deterministic_engine"] is True
    assert rect["breakdown"]["llm_involved"] is False

    ellip_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 1.0,
            "width": 0.5,
            "depth": 0.1,
            "shape_mode": "elliptical",
            "material_code": "hot_mix_asphalt",
        },
    )
    assert ellip_resp.status_code == 200
    assert ellip_resp.json()["volume_m3"] == pytest.approx((math.pi / 4.0) * 0.05, abs=1e-6)

    grid_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "shape_mode": "pixel_depth_grid",
            "depth_grid_m": [[0.04, 0.08], [0.02, 0.06]],
            "mask_grid": [[True, True], [False, True]],
            "pixel_gsd_mm": 100.0,
            "material_code": "rapid_set_concrete",
            "measurement_verification_status": "physically_verified",
            "calibration_reference": "Stereo-Cal-2026",
        },
    )
    assert grid_resp.status_code == 200
    grid_body = grid_resp.json()
    # (0.04 + 0.08 + 0.06) * 0.01 = 0.0018 m3
    assert grid_body["volume_m3"] == pytest.approx(0.0018)
    assert grid_body["measurement_verification_status"] == "physically_verified"
    assert grid_body["calibration_reference"] == "Stereo-Cal-2026"
    assert grid_body["breakdown"]["pixel_depth_integration"]["masked_cell_count"] == 3


def test_calculate_estimate_persist_saves_row_and_handles_missing_pothole_or_db(
    build_client: Callable[..., TestClient],
    client: TestClient,
    db_session: Session,
) -> None:
    # Missing pothole_id with persist=True -> 404
    missing = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 1.0,
            "width": 0.8,
            "depth": 0.06,
            "pothole_id": str(uuid.uuid4()),
            "persist": True,
        },
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    # Valid pothole in DB -> persist=True saves Estimate row linked to inspection & pothole
    inspection = Inspection(title="Estimate Persistence Survey")
    db_session.add(inspection)
    db_session.flush()
    pothole = Pothole(inspection_id=inspection.id, severity="high")
    db_session.add(pothole)
    db_session.commit()

    saved = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 1.2,
            "width": 0.8,
            "depth": 0.05,
            "pothole_id": str(pothole.id),
            "material_code": "hot_mix_asphalt",
            "persist": True,
        },
    )
    assert saved.status_code == 200
    saved_body = saved.json()
    assert saved_body["estimate_id"] is not None

    persisted_row = db_session.get(Estimate, uuid.UUID(saved_body["estimate_id"]))
    assert persisted_row is not None
    assert persisted_row.pothole_id == pothole.id
    assert persisted_row.inspection_id == inspection.id
    assert persisted_row.material_code == "hot_mix_asphalt"

    # Unconfigured DB + persist=True -> 503 DATABASE_UNAVAILABLE
    with build_client(database_url="") as no_db_client:
        no_db_resp = no_db_client.post(
            "/api/v1/estimates/calculate",
            json={"length": 1.0, "width": 1.0, "depth": 0.1, "persist": True},
        )
    assert no_db_resp.status_code == 503
    assert no_db_resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"length": -1.0, "width": 1.0, "depth": 0.1},
        {"length": 1.0, "width": 0.0, "depth": 0.1},
        {"shape_mode": "rectangular", "length": 1.0, "width": 1.0},
        {"shape_mode": "pixel_depth_grid", "depth_grid_m": [[0.1]]},
        {"length": 1.0, "width": 1.0, "depth": 0.1, "currency": "12$"},
        {"length": 1.0, "width": 1.0, "depth": 0.1, "material_code": "unknown_mix"},
        {"length": 1.0, "width": 1.0, "depth": 0.1, "compaction_allowance_pct": 150.0},
    ],
)
def test_calculate_estimate_validation_errors_return_422(
    client: TestClient,
    bad_payload: dict[str, object],
) -> None:
    response = client.post("/api/v1/estimates/calculate", json=bad_payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_calculate_estimate_small_positives_200_and_non_finite_json_422(
    client: TestClient,
) -> None:
    # 1cm x 1cm x 4mm
    small_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 1.0,
            "length_unit": "cm",
            "width": 1.0,
            "width_unit": "cm",
            "depth": 4.0,
            "depth_unit": "mm",
            "material_code": "hot_mix_asphalt",
        },
    )
    assert small_resp.status_code == 200
    small_body = small_resp.json()
    assert small_body["volume_m3"] > 0
    assert small_body["mass_kg"] > 0
    assert small_body["mass_tonnes"] > 0

    # 1mm cube
    mm_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "length": 1.0,
            "width": 1.0,
            "depth": 1.0,
            "dimension_unit": "mm",
            "material_code": "hot_mix_asphalt",
        },
    )
    assert mm_resp.status_code == 200
    assert mm_resp.json()["volume_m3"] > 0
    assert mm_resp.json()["mass_tonnes"] > 0

    # pixel_depth_grid [[0.01]] at 1mm GSD
    grid_resp = client.post(
        "/api/v1/estimates/calculate",
        json={
            "shape_mode": "pixel_depth_grid",
            "depth_grid_m": [[0.01]],
            "pixel_gsd_mm": 1.0,
            "material_code": "hot_mix_asphalt",
        },
    )
    assert grid_resp.status_code == 200
    assert grid_resp.json()["volume_m3"] > 0
    assert grid_resp.json()["mass_tonnes"] > 0

    # Non-finite JSON values (NaN and -Infinity) must return 422 VALIDATION_ERROR, never 500
    for raw_json in (
        '{"length": NaN, "width": 1.0, "depth": 0.1}',
        '{"length": -Infinity, "width": 1.0, "depth": 0.1}',
    ):
        resp = client.post(
            "/api/v1/estimates/calculate",
            content=raw_json,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
