"""Tests for photo -> RAG -> Vision AI -> material estimation -> pothole & report workflow."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import get_gemini_service
from app.services.ai.gemini import GeminiNotConfiguredError
from app.services.ai.vision import PotholeVisionOutput


def _valid_png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x01\x02\x03" * 32


class _FakeGeminiService:
    """Stub GeminiService returning deterministic structured vision analysis."""

    model = "gemini-2.5-flash"

    def is_configured(self) -> bool:
        return True

    def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        *,
        response_schema: Any = None,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        model: str | None = None,
    ) -> PotholeVisionOutput:
        assert len(image_bytes) > 0
        assert mime_type == "image/png"
        return PotholeVisionOutput(
            pothole_detected=True,
            damage_type="pothole",
            severity="high",
            confidence_score=0.91,
            estimated_length_m=0.80,
            estimated_width_m=0.60,
            estimated_depth_m=0.075,
            shape_mode="elliptical",
            recommended_material_code="hot_mix_asphalt",
            condition_summary="Deep wheel-path pothole with exposed granular base.",
            material_rationale="Dense-graded HMA recommended per pavement repair standard.",
            recommended_repair_steps=[
                "Clean loose debris and standing moisture.",
                "Apply tack coat to edges and fill with HMA.",
                "Compact in lifts until flush with pavement.",
            ],
        )


def test_knowledge_upload_and_image_content_serving(client: TestClient) -> None:
    guideline_text = (
        b"DOT Road Maintenance Manual: Potholes deeper than 50mm on arterial roads "
        b"shall use Hot Mix Asphalt (HMA) with bitumen tack coat emulsion."
    )
    upload_doc = client.post(
        "/api/v1/knowledge/documents/upload",
        data={"title": "DOT Maintenance Manual", "document_type": "repair_guideline"},
        files={"file": ("dot_manual.txt", guideline_text, "text/plain")},
    )
    assert upload_doc.status_code == 201
    doc_body = upload_doc.json()
    assert doc_body["title"] == "DOT Maintenance Manual"
    assert doc_body["chunk_count"] >= 1

    # Upload an image via standard upload and retrieve its binary content
    png_bytes = _valid_png_bytes()
    img_resp = client.post(
        "/api/v1/inspections/upload",
        data={"title": "Test Photo", "road_name_snapshot": "Oak Ave"},
        files={"file": ("road.png", png_bytes, "image/png")},
    )
    assert img_resp.status_code == 201
    image_id = img_resp.json()["image_id"]

    content_resp = client.get(f"/api/v1/inspections/images/{image_id}/content")
    assert content_resp.status_code == 200
    assert content_resp.headers["content-type"] == "image/png"
    assert content_resp.content == png_bytes

    # Clean up knowledge document
    del_resp = client.delete(f"/api/v1/knowledge/documents/{doc_body['id']}")
    assert del_resp.status_code == 204


def test_analyze_pothole_requires_gemini_when_unconfigured(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/inspections/analyze-pothole",
        files={"file": ("pothole.png", _valid_png_bytes(), "image/png")},
    )
    # Without GEMINI_API_KEY, service must honestly report 503 AI_NOT_CONFIGURED
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "AI_NOT_CONFIGURED"
    assert isinstance(GeminiNotConfiguredError("x"), Exception)


def test_analyze_pothole_end_to_end_creates_pothole_estimate_and_report(
    client: TestClient,
) -> None:
    # Upload custom guideline for RAG citation verification
    guideline = (
        b"Standard Repair Spec: Use hot_mix_asphalt for potholes over 50mm depth "
        b"and apply bitumen_tack_coat on perimeter walls."
    )
    doc_resp = client.post(
        "/api/v1/knowledge/documents/upload",
        data={"title": "Standard Repair Spec"},
        files={"file": ("repair_spec.txt", guideline, "text/plain")},
    )
    assert doc_resp.status_code == 201

    client.app.dependency_overrides[get_gemini_service] = lambda: _FakeGeminiService()
    try:
        resp = client.post(
            "/api/v1/inspections/analyze-pothole",
            data={"road_name": "Main St Mile 4", "currency": "USD"},
            files={"file": ("main_st_pothole.png", _valid_png_bytes(), "image/png")},
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_service, None)

    assert resp.status_code == 201
    body = resp.json()
    assert body["pothole_detected"] is True
    assert body["severity"] == "high"
    assert body["rag_context_used"] is True
    assert len(body["rag_citations"]) >= 1
    assert body["measurements"]["length_m"] == 0.8
    assert body["measurements"]["width_m"] == 0.6
    assert body["measurements"]["depth_m"] == 0.075
    assert len(body["materials"]) == 2  # HMA + Tack Coat
    assert body["total_mass_kg"] > 0
    assert body["pothole_id"] is not None
    assert body["report_id"] is not None

    # Verify image URL serves the uploaded file
    img_res = client.get(body["image_url"])
    assert img_res.status_code == 200
    assert img_res.content == _valid_png_bytes()

    # Verify Potholes list includes image_url, measurement, and material kg estimate
    potholes_res = client.get("/api/v1/potholes")
    assert potholes_res.status_code == 200
    items = potholes_res.json()["items"]
    assert len(items) == 1
    assert items[0]["image_url"] == body["image_url"]
    assert items[0]["latest_measurement"]["depth_m"] == 0.075
    assert items[0]["latest_estimate"]["mass_kg"] > 0

    # Patch repair status on logged pothole
    patch_res = client.patch(
        f"/api/v1/potholes/{body['pothole_id']}",
        json={"repair_status": "repaired"},
    )
    assert patch_res.status_code == 200

    # Verify auto-generated Report contains image_url, measurements, and materials
    reports_res = client.get("/api/v1/reports")
    assert reports_res.status_code == 200
    rep_items = reports_res.json()["items"]
    assert len(rep_items) == 1
    totals = rep_items[0]["totals_json"]
    assert totals["image_url"] == body["image_url"]
    assert totals["measurements"]["volume_m3"] > 0
    assert len(totals["materials"]) == 2
    assert totals["total_mass_kg"] == body["total_mass_kg"]
