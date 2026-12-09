"""API tests for domain CRUD endpoints (projects, roads, potholes, measurements, reports, docs)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def test_projects_roads_potholes_measurements_reports_and_docs_crud(
    client: TestClient,
) -> None:
    # 1. Create and list project
    proj_res = client.post(
        "/api/v1/projects",
        json={"name": "Corridor North", "code": "CN-2026"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    proj_list = client.get("/api/v1/projects")
    assert proj_list.status_code == 200
    assert proj_list.json()["total"] == 1
    assert proj_list.json()["items"][0]["id"] == project_id

    # Duplicate project code -> 400 BAD_REQUEST
    dup_res = client.post(
        "/api/v1/projects",
        json={"name": "Duplicate", "code": "CN-2026"},
    )
    assert dup_res.status_code == 400

    # 2. Create and list road
    road_res = client.post(
        "/api/v1/roads",
        json={"project_id": project_id, "name": "W. Madison St", "road_code": "WM-01"},
    )
    assert road_res.status_code == 201
    road_id = road_res.json()["id"]

    road_list = client.get("/api/v1/roads")
    assert road_list.status_code == 200
    assert road_list.json()["items"][0]["id"] == road_id

    # 3. Create inspection, then pothole, then measurement
    insp_res = client.post(
        "/api/v1/inspections",
        json={"title": "Madison Pass", "project_id": project_id, "road_id": road_id},
    )
    assert insp_res.status_code == 201
    inspection_id = insp_res.json()["id"]

    # Missing inspection_id -> 404
    missing_pothole = client.post(
        "/api/v1/potholes",
        json={"inspection_id": str(uuid.uuid4()), "severity": "high"},
    )
    assert missing_pothole.status_code == 404

    pothole_res = client.post(
        "/api/v1/potholes",
        json={"inspection_id": inspection_id, "road_id": road_id, "severity": "high"},
    )
    assert pothole_res.status_code == 201
    pothole_id = pothole_res.json()["id"]

    pothole_list = client.get("/api/v1/potholes?severity=high")
    assert pothole_list.status_code == 200
    assert pothole_list.json()["total"] == 1
    assert pothole_list.json()["items"][0]["id"] == pothole_id

    # Measurement create + filter by pothole_id
    meas_res = client.post(
        "/api/v1/measurements",
        json={
            "pothole_id": pothole_id,
            "length_m": 1.2,
            "width_m": 0.8,
            "depth_m": 0.08,
        },
    )
    assert meas_res.status_code == 201
    meas_id = meas_res.json()["id"]

    meas_list = client.get(f"/api/v1/measurements?pothole_id={pothole_id}")
    assert meas_list.status_code == 200
    assert meas_list.json()["total"] == 1
    assert meas_list.json()["items"][0]["id"] == meas_id

    # 4. Reports CRUD
    rep_res = client.post(
        "/api/v1/reports",
        json={"title": "Madison Corridor Summary", "project_id": project_id},
    )
    assert rep_res.status_code == 201
    rep_list = client.get("/api/v1/reports")
    assert rep_list.status_code == 200
    assert rep_list.json()["total"] == 1

    # 5. Knowledge documents CRUD
    doc_res = client.post(
        "/api/v1/knowledge/documents",
        json={
            "title": "IDOT Patching Manual",
            "source_filename": "idot_patching.pdf",
            "mime_type": "application/pdf",
            "storage_key": "docs/idot_patching.pdf",
            "project_id": project_id,
        },
    )
    assert doc_res.status_code == 201
    doc_list = client.get("/api/v1/knowledge/documents")
    assert doc_list.status_code == 200
    assert doc_list.json()["total"] == 1
