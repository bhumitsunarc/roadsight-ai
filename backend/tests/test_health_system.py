"""Black-box tests for health, database probe, system info, and X-Request-ID propagation."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient


def test_health_endpoint_returns_healthy_even_when_db_and_ai_unconfigured(
    build_client: Callable[..., TestClient],
) -> None:
    with build_client(database_url="", gemini_api_key="") as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["service"] == "roadsight-ai-backend"
    assert body["version"] == "0.1.0"
    assert body["environment"] == "test"
    assert "timestamp" in body


def test_database_health_healthy_sqlite(client: TestClient) -> None:
    response = client.get("/api/v1/health/database")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["configured"] is True
    assert body["reachable"] is True
    assert body["dialect"] == "sqlite"
    assert isinstance(body["latency_ms"], (int, float))
    assert body["latency_ms"] >= 0
    assert body["extensions"] == {"postgis": None, "pgvector": None}


def test_database_health_unconfigured_empty_url(
    build_client: Callable[..., TestClient],
) -> None:
    with build_client(database_url="") as client:
        response = client.get("/api/v1/health/database")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unconfigured"
    assert body["configured"] is False
    assert body["reachable"] is False
    assert body["dialect"] == "none"
    assert body["latency_ms"] is None
    assert body["extensions"] == {"postgis": None, "pgvector": None}


def test_database_health_unreachable_postgres_does_not_crash(
    build_client: Callable[..., TestClient],
) -> None:
    unreachable_pg = (
        "postgresql+psycopg://postgres:postgres@127.0.0.1:1/roadsight_missing?connect_timeout=1"
    )
    with build_client(database_url=unreachable_pg) as client:
        liveness = client.get("/api/v1/health")
        assert liveness.status_code == 200

        db_health = client.get("/api/v1/health/database")

    assert db_health.status_code == 200
    body = db_health.json()
    assert body["status"] == "unreachable"
    assert body["configured"] is True
    assert body["reachable"] is False
    assert body["dialect"] == "postgresql"
    assert body["extensions"] == {"postgis": None, "pgvector": None}


def test_database_health_unreachable_postgres_without_connect_timeout_bounds_latency(
    build_client: Callable[..., TestClient],
) -> None:
    unreachable_pg = "postgresql+psycopg://postgres:postgres@127.0.0.1:59999/roadsight_ai"
    start = time.perf_counter()
    with build_client(database_url=unreachable_pg) as client:
        db_health = client.get("/api/v1/health/database")
    elapsed = time.perf_counter() - start

    assert elapsed < 10.0
    assert db_health.status_code == 200
    body = db_health.json()
    assert body["status"] == "unreachable"
    assert body["configured"] is True
    assert body["reachable"] is False
    assert body["dialect"] == "postgresql"


def test_system_info_reports_capabilities_and_limits(client: TestClient) -> None:
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    body = response.json()
    assert body["app_name"] == "RoadSight AI"
    assert body["version"] == "0.1.0"
    assert body["environment"] == "test"
    assert body["storage"]["backend"] == "local"
    assert body["storage"]["max_upload_mb"] == 50
    assert set(body["storage"]["allowed_image_types"]) == {
        "image/jpeg",
        "image/png",
        "image/webp",
    }
    assert set(body["storage"]["allowed_video_types"]) == {
        "video/mp4",
        "video/quicktime",
        "video/webm",
    }
    assert body["database"] == {"configured": True, "dialect": "sqlite"}
    assert body["features"] == {
        "cv_detection": "stub",
        "cv_segmentation": "stub",
        "depth_estimation": "stub",
        "gemini_llm": "unconfigured",
        "rag_pipeline": "architecture_ready",
        "deterministic_estimator": "operational",
    }


def test_request_id_header_propagation_and_generation(client: TestClient) -> None:
    custom_id = "req-roadsight-acceptance-42"
    echoed = client.get("/api/v1/health", headers={"X-Request-ID": custom_id})
    assert echoed.status_code == 200
    assert echoed.headers.get("X-Request-ID") == custom_id

    generated = client.get("/api/v1/health")
    assert generated.status_code == 200
    generated_id = generated.headers.get("X-Request-ID")
    assert generated_id is not None
    parsed_uuid = uuid.UUID(generated_id)
    assert parsed_uuid.version == 4

    missing_resp = client.get(
        f"/api/v1/inspections/{uuid.uuid4()}",
        headers={"X-Request-ID": "req-err-trace-99"},
    )
    assert missing_resp.status_code == 404
    assert missing_resp.headers.get("X-Request-ID") == "req-err-trace-99"
    assert missing_resp.json()["error"]["request_id"] == "req-err-trace-99"
