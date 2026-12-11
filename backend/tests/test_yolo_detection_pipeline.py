"""Tests for YOLO pothole detection, segmentation masks, annotation, deduplication, and metrics."""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_yolo_service
from app.core.config import Settings
from app.models import Estimate, InspectionImage, Measurement, Pothole, Report
from app.services.cv.evaluation import (
    BoxGroundTruth,
    BoxPrediction,
    evaluate_predictions_against_ground_truth,
    evaluate_yolo_dataset,
)
from app.services.cv.yolo_detector import (
    CVWeightsInvalidError,
    CVWeightsMissingError,
    YOLOPotholeService,
)


def _real_png_bytes(width: int = 320, height: int = 240) -> bytes:
    arr = np.full((height, width, 3), 75, dtype=np.uint8)
    # Paint two darker pothole patches so visual image resembles pavement
    arr[40:110, 50:140] = 35
    arr[130:210, 170:280] = 28
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


class _FakeYOLOModel:
    """Deterministic Ultralytics-compatible mock model returning 2 segmented potholes."""

    names = {0: "pothole"}

    def predict(
        self,
        *,
        source: Any,
        conf: float,
        iou: float,
        imgsz: int,
        device: str,
        half: bool = False,
        verbose: bool = False,
    ) -> list[Any]:
        _ = (source, iou, imgsz, device, half, verbose)
        all_boxes = [
            [50.0, 40.0, 140.0, 110.0],
            [170.0, 130.0, 280.0, 210.0],
        ]
        all_confs = [0.92, 0.74]
        all_cls = [0, 0]
        all_masks = [
            np.array([[55.0, 44.0], [135.0, 46.0], [136.0, 105.0], [52.0, 104.0]]),
            np.array([[175.0, 134.0], [274.0, 136.0], [276.0, 206.0], [172.0, 204.0]]),
        ]

        keep = [i for i, score in enumerate(all_confs) if score >= conf]
        boxes_obj = SimpleNamespace(
            xyxy=np.array([all_boxes[i] for i in keep]) if keep else np.empty((0, 4)),
            conf=np.array([all_confs[i] for i in keep]) if keep else np.empty((0,)),
            cls=np.array([all_cls[i] for i in keep]) if keep else np.empty((0,)),
        )
        masks_obj = SimpleNamespace(xy=[all_masks[i] for i in keep]) if keep else None
        return [SimpleNamespace(names=self.names, boxes=boxes_obj, masks=masks_obj)]


def test_yolo_service_reports_missing_weights_honestly(tmp_path: Path) -> None:
    missing_path = tmp_path / "does_not_exist.pt"
    settings = Settings(YOLO_MODEL_PATH=str(missing_path), YOLO_MODEL_NAME="yolo11s-seg")
    svc = YOLOPotholeService(settings=settings)

    desc = svc.describe()
    assert desc.status == "not_integrated"
    assert desc.ready is False
    assert svc.is_weights_available() is False

    with pytest.raises(CVWeightsMissingError):
        svc.detect_and_segment(_real_png_bytes())


def test_yolo_service_rejects_unfinetuned_coco_80_weights() -> None:
    coco_names = {idx: f"coco_class_{idx}" for idx in range(80)}
    fake_coco = SimpleNamespace(names=coco_names, predict=lambda **_: [])
    svc = YOLOPotholeService(yolo_model=fake_coco)

    with pytest.raises(CVWeightsInvalidError):
        svc.detect_and_segment(_real_png_bytes())


def test_yolo_service_multi_pothole_detection_segmentation_and_annotation() -> None:
    svc = YOLOPotholeService(yolo_model=_FakeYOLOModel())
    run = svc.detect_and_segment(_real_png_bytes(320, 240))

    assert run.image_width_px == 320
    assert run.image_height_px == 240
    assert len(run.detections) == 2
    assert run.detections[0].index == 1
    assert run.detections[0].confidence == pytest.approx(0.92)
    assert run.detections[0].has_mask is True
    assert len(run.detections[0].polygon_xy) == 4
    assert run.detections[1].index == 2
    assert run.detections[1].confidence == pytest.approx(0.74)

    # Annotated bytes must be a valid PNG with matching resolution
    assert run.annotated_image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(io.BytesIO(run.annotated_image_bytes)) as annotated:
        assert annotated.size == (320, 240)

    # Check abstract interface methods also work seamlessly
    det_res = svc.detect(_real_png_bytes(), confidence_threshold=0.8)
    assert det_res.status == "operational"
    assert len(det_res.detections) == 1
    seg_res = svc.segment(_real_png_bytes())
    assert seg_res.status == "operational"
    assert len(seg_res.masks) == 2


def test_yolo_service_multiscale_recovers_large_potholes_and_nms_deduplicates() -> None:
    class _ScaleSensitiveYOLO:
        names = {0: "pothole"}

        def predict(self, *, imgsz: int, **_: Any) -> list[Any]:
            if imgsz == 640:
                # Simulate big pothole missed at 640px while small crack box appears weakly
                return [
                    SimpleNamespace(
                        names=self.names,
                        boxes=SimpleNamespace(
                            xyxy=np.array([[20.0, 20.0, 260.0, 180.0]]),
                            conf=np.array([0.28]),
                            cls=np.array([0]),
                        ),
                        masks=None,
                    )
                ]
            if imgsz == 416:
                # Overlapping large pothole detected at higher confidence + segmentation mask
                return [
                    SimpleNamespace(
                        names=self.names,
                        boxes=SimpleNamespace(
                            xyxy=np.array([[22.0, 21.0, 258.0, 179.0]]),
                            conf=np.array([0.46]),
                            cls=np.array([0]),
                        ),
                        masks=SimpleNamespace(
                            xy=[np.array([[25.0, 25.0], [255.0, 25.0], [255.0, 175.0]])]
                        ),
                    )
                ]
            return [SimpleNamespace(names=self.names, boxes=None, masks=None)]

    svc = YOLOPotholeService(
        settings=Settings(_env_file=None, YOLO_MULTI_SCALE=True, YOLO_IMAGE_SIZE=640),
        yolo_model=_ScaleSensitiveYOLO(),
    )
    run = svc.detect_and_segment(_real_png_bytes(320, 240), confidence_threshold=0.25)
    assert len(run.detections) == 1
    assert run.detections[0].confidence == pytest.approx(0.46)
    assert run.detections[0].has_mask is True


def test_api_detect_endpoint_saves_potholes_annotated_png_and_prevents_duplicates(
    client: TestClient,
    db_session: Session,
) -> None:
    up = client.post(
        "/api/v1/inspections/upload",
        data={"title": "Oak Corridor Survey", "road_name_snapshot": "Oak Corridor"},
        files={"file": ("oak_road.png", _real_png_bytes(), "image/png")},
    )
    assert up.status_code == 201
    image_id = up.json()["image_id"]

    # 1. Missing weights -> honest 503 error AND persisted status='weights_missing'
    missing_resp = client.post(f"/api/v1/inspections/images/{image_id}/detect", json={})
    assert missing_resp.status_code == 503
    assert missing_resp.json()["error"]["code"] == "AI_NOT_CONFIGURED"

    status_resp = client.get(f"/api/v1/inspections/images/{image_id}/detections")
    assert status_resp.status_code == 200
    assert status_resp.json()["detection_status"] == "weights_missing"
    assert "not found" in (status_resp.json()["error_message"] or "").lower()

    # 2. Override with YOLO service -> creates 2 potholes + annotated PNG
    client.app.dependency_overrides[get_yolo_service] = lambda: YOLOPotholeService(
        yolo_model=_FakeYOLOModel()
    )
    try:
        det_resp = client.post(
            f"/api/v1/inspections/images/{image_id}/detect",
            json={"confidence_threshold": 0.25},
        )
        assert det_resp.status_code == 200
        body = det_resp.json()
        assert body["detection_status"] == "completed"
        assert body["reused_existing"] is False
        assert body["detected_count"] == 2
        assert body["annotated_image_url"] == f"/api/v1/inspections/images/{image_id}/annotated"
        assert len(body["detections"]) == 2
        assert body["detections"][0]["has_mask"] is True
        assert body["detections"][0]["bbox_json"]["x_min_px"] == pytest.approx(50.0)

        # Annotated endpoint serves real PNG
        ann_img = client.get(body["annotated_image_url"])
        assert ann_img.status_code == 200
        assert ann_img.headers["content-type"] == "image/png"
        assert ann_img.content.startswith(b"\x89PNG\r\n\x1a\n")

        # Repeated call without force_reprocess reuses existing without duplicates
        repeat_resp = client.post(
            f"/api/v1/inspections/images/{image_id}/detect",
            json={},
        )
        assert repeat_resp.status_code == 200
        assert repeat_resp.json()["reused_existing"] is True
        db_count = db_session.scalar(
            select(func.count(Pothole.id)).where(Pothole.image_id == uuid.UUID(image_id))
        )
        assert db_count == 2

        # Preserve any manually verified pothole when force_reprocess=True runs
        first_pothole_id = uuid.UUID(body["detections"][0]["pothole_id"])
        db_session.add(
            Measurement(
                pothole_id=first_pothole_id,
                length_m=0.6,
                width_m=0.5,
                depth_m=0.07,
                volume_m3=0.021,
                verification_status="physically_verified",
                calibration_status="calibrated",
                measurement_source="manual",
                is_manually_verified=True,
            )
        )
        db_session.commit()

        reprocess_resp = client.post(
            f"/api/v1/inspections/images/{image_id}/detect",
            json={"force_reprocess": True, "confidence_threshold": 0.8},
        )
        assert reprocess_resp.status_code == 200
        assert reprocess_resp.json()["reused_existing"] is False
        assert reprocess_resp.json()["detected_count"] == 1
        assert reprocess_resp.json()["detections"][0]["pothole_id"] == str(first_pothole_id)

        # Verify InspectionImage metadata persisted cleanly
        db_img = db_session.get(InspectionImage, uuid.UUID(image_id))
        assert db_img is not None
        assert db_img.detection_status == "completed"
        assert db_img.annotated_storage_key is not None
    finally:
        client.app.dependency_overrides.clear()


def test_detection_evaluation_metrics_precision_recall_ap_and_missing_files(tmp_path: Path) -> None:
    preds = [
        BoxPrediction("img1", 10, 10, 100, 100, confidence=0.95),  # TP
        BoxPrediction("img1", 10, 10, 100, 100, confidence=0.60),  # duplicate -> FP
        BoxPrediction("img2", 200, 200, 240, 240, confidence=0.80),  # FP (no GT match)
    ]
    gts = [
        BoxGroundTruth("img1", 12, 12, 98, 98),
        BoxGroundTruth("img2", 0, 0, 50, 50),  # missed -> FN
    ]
    report = evaluate_predictions_against_ground_truth(
        preds,
        gts,
        iou_threshold=0.5,
        inference_times_ms=[14.0, 18.0],
    )
    assert report.true_positives == 1
    assert report.false_positives == 2
    assert report.false_negatives == 1
    assert report.precision == pytest.approx(1 / 3, abs=1e-4)
    assert report.recall == pytest.approx(0.5, abs=1e-4)
    assert report.average_precision > 0.0
    assert report.mean_inference_ms == pytest.approx(16.0)

    with pytest.raises(FileNotFoundError):
        evaluate_yolo_dataset(tmp_path / "missing.pt", tmp_path / "missing.yaml")


def test_reports_enrich_with_yolo_annotated_image_by_inspection_or_sha256(
    client: TestClient,
    db_session: Session,
) -> None:
    png_bytes = _real_png_bytes()
    # First inspection has a report created WITHOUT YOLO weights (e.g. Gemini-only pass)
    up_orig = client.post(
        "/api/v1/inspections/upload",
        data={"title": "Crosswalk Survey", "road_name_snapshot": "Main St"},
        files={"file": ("roadissue.png", png_bytes, "image/png")},
    )
    assert up_orig.status_code == 201
    insp_a_id = up_orig.json()["inspection_id"]
    img_a_id = up_orig.json()["image_id"]

    rep = Report(
        inspection_id=uuid.UUID(insp_a_id),
        title="Pothole Repair Report — Main St",
        report_type="pothole_repair_report",
        status="final",
        totals_json={
            "image_id": img_a_id,
            "image_url": f"/api/v1/inspections/images/{img_a_id}/content",
        },
    )
    db_session.add(rep)
    db_session.commit()

    # Second upload of the same photo runs YOLO detection
    up_yolo = client.post(
        "/api/v1/inspections/upload",
        data={"title": "Crosswalk YOLO Pass", "road_name_snapshot": "Main St"},
        files={"file": ("roadissue_copy.png", png_bytes, "image/png")},
    )
    assert up_yolo.status_code == 201
    img_b_id = up_yolo.json()["image_id"]

    client.app.dependency_overrides[get_yolo_service] = lambda: YOLOPotholeService(
        yolo_model=_FakeYOLOModel()
    )
    try:
        det_resp = client.post(f"/api/v1/inspections/images/{img_b_id}/detect", json={})
        assert det_resp.status_code == 200

        reports_resp = client.get("/api/v1/reports")
        assert reports_resp.status_code == 200
        item = reports_resp.json()["items"][0]
        assert item["totals_json"]["annotated_image_url"] == (
            f"/api/v1/inspections/images/{img_b_id}/annotated"
        )
        assert len(item["totals_json"]["yolo_detections"]) == 2
    finally:
        client.app.dependency_overrides.clear()


def test_yolo_suppresses_upper_horizon_green_foliage_false_positives() -> None:
    arr = np.full((200, 300, 3), 85, dtype=np.uint8)
    # Paint top 40% green foliage canopy and blue sky corner
    arr[0:80, :, :] = [45, 130, 50]  # RGB green foliage
    arr[115:180, 90:210, :] = 35    # Darker road pothole area
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    img_bytes = buf.getvalue()

    class _HorizonFalsePositiveYOLO:
        names = {0: "pothole"}

        def predict(self, **_: Any) -> list[Any]:
            return [
                SimpleNamespace(
                    names=self.names,
                    boxes=SimpleNamespace(
                        xyxy=np.array(
                            [
                                [2.0, 0.0, 120.0, 76.0],      # green trees top-left
                                [90.0, 115.0, 210.0, 180.0],  # real road pothole below
                            ]
                        ),
                        conf=np.array([0.62, 0.41]),
                        cls=np.array([0, 0]),
                    ),
                    masks=None,
                )
            ]

    svc = YOLOPotholeService(
        settings=Settings(_env_file=None, YOLO_MULTI_SCALE=False),
        yolo_model=_HorizonFalsePositiveYOLO(),
    )
    run = svc.detect_and_segment(img_bytes, confidence_threshold=0.25)
    assert len(run.detections) == 1
    assert run.detections[0].confidence == pytest.approx(0.41)
    assert run.detections[0].y_min_px >= 100.0


def test_analyze_pothole_localizes_big_crack_via_vision_ai_when_yolo_finds_none(
    client: TestClient,
) -> None:
    from app.api.deps import get_gemini_service
    from app.services.ai.vision import PotholeVisionOutput

    class _CrackVisionGemini:
        model = "gemini-2.5-flash"

        def is_configured(self) -> bool:
            return True

        def analyze_image(self, *args: Any, **kwargs: Any) -> PotholeVisionOutput:
            _ = (args, kwargs)
            return PotholeVisionOutput(
                pothole_detected=True,
                damage_type="pavement_heave",
                severity="critical",
                confidence_score=0.91,
                estimated_length_m=2.2,
                estimated_width_m=0.85,
                estimated_depth_m=0.11,
                shape_mode="rectangular",
                surface_condition_observed="standing_water",
                road_surface_observed="asphalt",
                base_layer_damage_visible=True,
                recommended_material_code="cold_mix_asphalt",
                condition_summary="Buckled asphalt slab and deep transverse crack with water.",
                material_rationale="Wet structural heave requires base repair and cold mix.",
                recommended_repair_steps=["Cut buckled slab", "Compact base", "Fill with mix"],
                defect_x_min=0.15,
                defect_y_min=0.52,
                defect_x_max=0.85,
                defect_y_max=0.90,
            )

    class _EmptyYOLO:
        names = {0: "pothole"}

        def predict(self, **_: Any) -> list[Any]:
            return [SimpleNamespace(names=self.names, boxes=None, masks=None)]

    client.app.dependency_overrides[get_gemini_service] = lambda: _CrackVisionGemini()
    client.app.dependency_overrides[get_yolo_service] = lambda: YOLOPotholeService(
        yolo_model=_EmptyYOLO()
    )
    try:
        resp = client.post(
            "/api/v1/inspections/analyze-pothole",
            files={"file": ("buckled_crack.png", _real_png_bytes(300, 200), "image/png")},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["pothole_detected"] is True
        assert body["damage_type"] == "pavement_heave"
        assert body["yolo_status"] == "vision_localized"
        assert body["annotated_image_url"] is not None
        assert len(body["yolo_detections"]) == 1
        assert body["yolo_detections"][0]["bbox_json"]["y_min"] == pytest.approx(0.52)

        ann_resp = client.get(body["annotated_image_url"])
        assert ann_resp.status_code == 200
        assert ann_resp.content.startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        client.app.dependency_overrides.clear()


def test_yolo_tiled_offset_mapping_and_containment_nms() -> None:
    """Tile detections shift cleanly to full-frame coordinates and suppress fragments."""
    svc = YOLOPotholeService(yolo_model=_FakeYOLOModel())

    tile_raw = [
        SimpleNamespace(
            names={0: "pothole"},
            boxes=SimpleNamespace(
                xyxy=np.array([[10.0, 20.0, 60.0, 50.0]]),
                conf=np.array([0.82]),
                cls=np.array([0]),
            ),
            masks=SimpleNamespace(
                xy=[np.array([[12.0, 22.0], [58.0, 24.0], [57.0, 48.0], [14.0, 47.0]])]
            ),
        )
    ]
    shifted = svc._extract_instances(
        tile_raw,
        svc._injected_model,
        width_px=640,
        height_px=480,
        offset_x=120.0,
        offset_y=90.0,
    )
    assert len(shifted) == 1
    assert shifted[0].x_min_px == pytest.approx(130.0)
    assert shifted[0].y_min_px == pytest.approx(110.0)
    assert shifted[0].x_max_px == pytest.approx(180.0)
    assert shifted[0].y_max_px == pytest.approx(140.0)
    assert shifted[0].polygon_xy[0] == pytest.approx([132.0, 112.0])

    # A full-frame box enclosing `shifted[0]` plus a distant distinct box:
    full_raw = [
        SimpleNamespace(
            names={0: "pothole"},
            boxes=SimpleNamespace(
                xyxy=np.array(
                    [
                        [125.0, 105.0, 185.0, 145.0],  # encloses shifted[0] -> keeps higher conf
                        [400.0, 300.0, 520.0, 410.0],  # distinct second pothole
                    ]
                ),
                conf=np.array([0.90, 0.71]),
                cls=np.array([0, 0]),
            ),
            masks=None,
        )
    ]
    full_instances = svc._extract_instances(
        full_raw, svc._injected_model, width_px=640, height_px=480
    )
    merged = svc._merge_multiscale_instances(
        full_instances + shifted,
        iou_threshold=0.45,
    )
    assert len(merged) == 2
    assert [m.index for m in merged] == [1, 2]
    assert merged[0].confidence == pytest.approx(0.90)
    assert merged[1].confidence == pytest.approx(0.71)


def test_analyze_pothole_persists_multi_pothole_measurements_estimates_and_warning(
    client: TestClient,
    db_session: Session,
) -> None:
    """Multi-pothole detection persists Measurements, Estimates, and Report breakdown."""
    from app.api.deps import get_gemini_service
    from app.services.ai.vision import PotholeVisionOutput

    class _FakeMultiPotholeGemini:
        model = "gemini-2.5-flash"

        def is_configured(self) -> bool:
            return True

        def analyze_image(self, *args: Any, **kwargs: Any) -> PotholeVisionOutput:
            _ = (args, kwargs)
            return PotholeVisionOutput(
                pothole_detected=True,
                estimated_pothole_count=5,
                damage_type="pothole",
                severity="high",
                confidence_score=0.90,
                estimated_length_m=0.80,
                estimated_width_m=0.60,
                estimated_depth_m=0.08,
                shape_mode="bowl_paraboloid",
                surface_condition_observed="wet",
                road_surface_observed="asphalt",
                base_layer_damage_visible=False,
                recommended_material_code="cold_mix_asphalt",
                condition_summary="Multiple wet potholes along road section.",
                material_rationale="Cold mix asphalt recommended due to wet pavement.",
                recommended_repair_steps=["Clean cavities", "Place and compact cold mix"],
            )

    client.app.dependency_overrides[get_gemini_service] = lambda: _FakeMultiPotholeGemini()
    client.app.dependency_overrides[get_yolo_service] = lambda: YOLOPotholeService(
        yolo_model=_FakeYOLOModel()
    )
    try:
        resp = client.post(
            "/api/v1/inspections/analyze-pothole",
            files={"file": ("multi_road.png", _real_png_bytes(320, 240), "image/png")},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["total_potholes"] == 2
        assert body["estimated_pothole_count"] == 5
        assert len(body["pothole_breakdown"]) == 2
        assert body["pothole_breakdown"][0]["index"] == 1
        assert body["pothole_breakdown"][1]["index"] == 2
        assert sum(b["total_mass_kg"] for b in body["pothole_breakdown"]) == pytest.approx(
            body["total_mass_kg"], abs=0.05
        )
        assert any(
            "~5 defects" in w and "2 foreground/midground" in w for w in body["warnings"]
        )

        insp_id = uuid.UUID(body["inspection_id"])
        pothole_count = db_session.scalar(
            select(func.count(Pothole.id)).where(Pothole.inspection_id == insp_id)
        )
        meas_count = db_session.scalar(
            select(func.count(Measurement.id))
            .join(Pothole, Measurement.pothole_id == Pothole.id)
            .where(Pothole.inspection_id == insp_id)
        )
        est_count = db_session.scalar(
            select(func.count(Estimate.id))
            .join(Pothole, Estimate.pothole_id == Pothole.id)
            .where(Pothole.inspection_id == insp_id)
        )
        assert pothole_count == 2
        assert meas_count == 2
        assert est_count == 2

        report_row = db_session.scalar(select(Report).where(Report.inspection_id == insp_id))
        assert report_row is not None
        assert report_row.totals_json["total_potholes"] == 2
        assert report_row.totals_json["estimated_pothole_count"] == 5
        assert len(report_row.totals_json["pothole_breakdown"]) == 2
    finally:
        client.app.dependency_overrides.clear()
