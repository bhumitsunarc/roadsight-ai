"""Black-box API tests for /api/v1/inspections CRUD and media upload validation."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, Road


def _valid_png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x01\x02\x03" * 32


def _valid_jpeg_bytes() -> bytes:
    return b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"\x00" * 64


def _valid_mp4_bytes() -> bytes:
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64


def test_create_and_get_inspection_with_fk_checks(
    client: TestClient,
    db_session: Session,
) -> None:
    # Missing project_id -> 404
    missing_proj = client.post(
        "/api/v1/inspections",
        json={"title": "Main St Survey", "project_id": str(uuid.uuid4())},
    )
    assert missing_proj.status_code == 404
    assert missing_proj.json()["error"]["code"] == "NOT_FOUND"

    # Missing road_id -> 404
    missing_road = client.post(
        "/api/v1/inspections",
        json={"title": "Main St Survey", "road_id": str(uuid.uuid4())},
    )
    assert missing_road.status_code == 404
    assert missing_road.json()["error"]["code"] == "NOT_FOUND"

    # Valid project + road in DB -> 201
    project = Project(name="District 4 Rehab", code="D4-2026")
    db_session.add(project)
    db_session.flush()
    road = Road(project_id=project.id, name="I-95 Northbound", road_code="I95-NB")
    db_session.add(road)
    db_session.commit()

    created = client.post(
        "/api/v1/inspections",
        json={
            "title": "I-95 Northbound Mile 14 Survey",
            "description": "Rutting and pothole check",
            "project_id": str(project.id),
            "road_id": str(road.id),
            "road_name_snapshot": "I-95 Northbound",
            "inspector_name": "A. Rivera",
            "capture_source": "dashcam",
            "latitude": 38.9072,
            "longitude": -77.0369,
            "weather_conditions": "Clear",
            "metadata_json": {"vehicle": "Van-03"},
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "I-95 Northbound Mile 14 Survey"
    assert body["status"] == "pending"
    assert body["project_id"] == str(project.id)
    assert body["road_id"] == str(road.id)
    assert body["images"] == []
    assert body["pothole_count"] == 0

    fetched = client.get(f"/api/v1/inspections/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]

    not_found = client.get(f"/api/v1/inspections/{uuid.uuid4()}")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "NOT_FOUND"


def test_list_inspections_pagination_filters_and_unconfigured_db(
    build_client: Callable[..., TestClient],
    client: TestClient,
) -> None:
    empty = client.get("/api/v1/inspections")
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0

    for idx, (title, road_snap) in enumerate(
        [
            ("Oak Street Morning Run", "Oak Street"),
            ("Pine Avenue Afternoon Run", "Pine Avenue"),
            ("Oak Bridge Expansion Check", "Oak Bridge"),
        ]
    ):
        resp = client.post(
            "/api/v1/inspections",
            json={"title": title, "road_name_snapshot": road_snap},
        )
        assert resp.status_code == 201, f"failed on index {idx}"

    # Upload an image to one inspection so status filter distinguishes uploaded vs pending
    first_id = client.get("/api/v1/inspections").json()["items"][0]["id"]
    up = client.post(
        "/api/v1/inspections/upload",
        data={"inspection_id": first_id},
        files={"file": ("oak.png", _valid_png_bytes(), "image/png")},
    )
    assert up.status_code == 201

    page_1 = client.get("/api/v1/inspections", params={"page": 1, "page_size": 2})
    assert page_1.status_code == 200
    p1 = page_1.json()
    assert len(p1["items"]) == 2
    assert p1["total"] == 3
    assert p1["total_pages"] == 2

    page_2 = client.get("/api/v1/inspections", params={"page": 2, "page_size": 2})
    assert page_2.status_code == 200
    assert len(page_2.json()["items"]) == 1

    uploaded_only = client.get("/api/v1/inspections", params={"status": "uploaded"})
    assert uploaded_only.status_code == 200
    assert uploaded_only.json()["total"] == 1
    assert uploaded_only.json()["items"][0]["id"] == first_id
    assert uploaded_only.json()["items"][0]["image_count"] == 1

    search_oak = client.get("/api/v1/inspections", params={"search": "OAK"})
    assert search_oak.status_code == 200
    assert search_oak.json()["total"] == 2

    with build_client(database_url="") as no_db_client:
        unavailable = no_db_client.get("/api/v1/inspections")
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_upload_valid_png_jpeg_and_mp4_persists_to_temp_storage(
    tmp_path: Path,
    build_client: Callable[..., TestClient],
) -> None:
    storage_dir = tmp_path / "custom_uploads"
    with build_client(storage_path=storage_dir) as client:
        png_bytes = _valid_png_bytes()
        png_resp = client.post(
            "/api/v1/inspections/upload",
            data={
                "title": "PNG Upload Survey",
                "road_name_snapshot": "Elm Blvd",
                "latitude": "37.7749",
                "longitude": "-122.4194",
                "capture_source": "drone",
            },
            files={"file": ("pothole_01.png", png_bytes, "image/png")},
        )
        assert png_resp.status_code == 201
        png_body = png_resp.json()
        assert png_body["media_type"] == "image"
        assert png_body["mime_type"] == "image/png"
        assert png_body["file_size_bytes"] == len(png_bytes)
        assert png_body["sha256_checksum"] == hashlib.sha256(png_bytes).hexdigest()
        assert png_body["storage_backend"] == "local"
        assert png_body["status"] == "uploaded"
        assert png_body["cv_pipeline_status"] == "not_integrated"
        assert (storage_dir / png_body["storage_key"]).is_file()

        # Upload MP4 attached to the same inspection
        mp4_bytes = _valid_mp4_bytes()
        mp4_resp = client.post(
            "/api/v1/inspections/upload",
            data={"inspection_id": png_body["inspection_id"]},
            files={"file": ("dashcam_clip.mp4", mp4_bytes, "video/mp4")},
        )
        assert mp4_resp.status_code == 201
        mp4_body = mp4_resp.json()
        assert mp4_body["inspection_id"] == png_body["inspection_id"]
        assert mp4_body["media_type"] == "video"
        assert (storage_dir / mp4_body["storage_key"]).is_file()

        # Upload JPEG as well
        jpg_resp = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("cracks.jpg", _valid_jpeg_bytes(), "image/jpeg")},
        )
        assert jpg_resp.status_code == 201
        assert jpg_resp.json()["media_type"] == "image"

        detail = client.get(f"/api/v1/inspections/{png_body['inspection_id']}")
        assert detail.status_code == 200
        assert len(detail.json()["images"]) == 2


def test_upload_validation_rejections_404_415_400_413(
    tmp_path: Path,
    build_client: Callable[..., TestClient],
) -> None:
    storage_dir = tmp_path / "reject_uploads"
    with build_client(storage_path=storage_dir, max_upload_size_mb=1) as client:
        # 404 for nonexistent inspection_id
        missing_insp = client.post(
            "/api/v1/inspections/upload",
            data={"inspection_id": str(uuid.uuid4())},
            files={"file": ("valid.png", _valid_png_bytes(), "image/png")},
        )
        assert missing_insp.status_code == 404
        assert missing_insp.json()["error"]["code"] == "NOT_FOUND"

        # 415 bad extension (.exe / .txt)
        bad_ext = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
        )
        assert bad_ext.status_code == 415
        assert bad_ext.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        bad_txt = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("notes.txt", b"hello road", "text/plain")},
        )
        assert bad_txt.status_code == 415

        # 415 extension/MIME mismatch
        mismatch = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("photo.png", _valid_png_bytes(), "image/jpeg")},
        )
        assert mismatch.status_code == 415

        # 415 spoofed executable magic bytes with .png extension and image/png MIME
        spoofed = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("spoof.png", b"MZ\x90\x00\x03\x00\x00\x00", "image/png")},
        )
        assert spoofed.status_code == 415
        assert spoofed.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        # 400 empty 0-byte file
        empty_file = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("empty.png", b"", "image/png")},
        )
        assert empty_file.status_code == 400
        assert empty_file.json()["error"]["code"] == "BAD_REQUEST"

        # 413 oversize (> 1 MiB)
        oversize_payload = b"\x89PNG\r\n\x1a\n" + (b"A" * (1024 * 1024 + 128))
        oversize = client.post(
            "/api/v1/inspections/upload",
            files={"file": ("huge.png", oversize_payload, "image/png")},
        )
        assert oversize.status_code == 413
        assert oversize.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
