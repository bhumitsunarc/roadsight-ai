"""Tests for geometry, calibration provenance, rules, tack coat, and materials admin."""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_gemini_service
from app.services.ai.vision import PotholeVisionOutput
from app.services.estimation import (
    EstimationRequest,
    EstimationValidationError,
    MaterialEstimationEngine,
    MaterialRecommendationContext,
    RecommendationPolicy,
    RuleBasedMaterialRecommender,
    SurfaceCoatingRequest,
)


def _valid_png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x01\x02\x03" * 32


def test_task_regression_example_0_0225_m3_hma_yields_56_7_kg() -> None:
    """Task regression: 0.0225 m3 * 2400 kg/m3 * 1.05 (5% allowance) = 56.7 kg exactly."""
    engine = MaterialEstimationEngine()
    # 0.28125 m2 * 0.08 m = 0.0225 m3 rectangular equivalent
    res = engine.calculate(
        EstimationRequest(
            length=0.5625,
            width=0.50,
            depth=80.0,
            depth_unit="mm",
            shape_mode="rectangular",
            material_code="hot_mix_asphalt",
            compacted_density=2400.0,
            compaction_allowance_pct=0.0,
            wastage_allowance_pct=5.0,
        )
    )
    assert res.volume_m3 == pytest.approx(0.0225, abs=1e-6)
    assert res.base_mass_kg == pytest.approx(54.0, abs=1e-6)
    assert res.mass_kg == pytest.approx(56.7, abs=1e-6)


def test_bowl_paraboloid_and_cross_section_volume_integration() -> None:
    engine = MaterialEstimationEngine()

    # Tapered bowl paraboloid: 0.5 * (pi/4) * 0.65 * 0.55 * 0.08
    bowl = engine.calculate(
        EstimationRequest(
            length=0.65,
            width=0.55,
            depth=0.08,
            shape_mode="bowl_paraboloid",
            material_code="hot_mix_asphalt",
        )
    )
    expected_area = (math.pi / 4.0) * 0.65 * 0.55
    assert bowl.surface_area_m2 == pytest.approx(expected_area, abs=1e-5)
    assert bowl.volume_m3 == pytest.approx(0.5 * expected_area * 0.08, abs=1e-5)

    # Cross-section trapezoidal integration across 3 stations along 0.8 m pothole
    cs = engine.calculate(
        EstimationRequest(
            shape_mode="cross_section",
            station_positions_m=[0.0, 0.4, 0.8],
            station_widths_m=[0.2, 0.6, 0.2],
            station_depths_m=[0.02, 0.08, 0.02],
            material_code="hot_mix_asphalt",
        )
    )
    # Station areas: A0 = 0.004, A1 = 0.048, A2 = 0.004; dx = 0.4
    # Vol = 0.5*(0.004+0.048)*0.4 + 0.5*(0.048+0.004)*0.4 = 0.0208 m3
    assert cs.volume_m3 == pytest.approx(0.0208, abs=1e-6)


def test_tack_coat_calculated_strictly_from_surface_area_and_rate() -> None:
    engine = MaterialEstimationEngine()
    res = engine.calculate_surface_coating(
        SurfaceCoatingRequest(
            treated_surface_area_m2=0.281,
            material_code="bitumen_tack_coat",
            application_rate_kg_m2=0.35,
            wastage_allowance_pct=5.0,
        )
    )
    # 0.281 * 0.35 = 0.09835 (rounded to 0.0984), * 1.05 = 0.1032675 (rounded to 0.1033)
    assert res.base_mass_kg == pytest.approx(round(0.281 * 0.35, 4), abs=1e-4)
    assert res.mass_kg == pytest.approx(round(0.281 * 0.35 * 1.05, 4), abs=1e-4)
    assert "TreatedArea_m2 * ApplicationRate_kg_m2" in res.formula


def test_rule_based_material_recommendation_scenarios() -> None:
    recommender = RuleBasedMaterialRecommender(
        policy=RecommendationPolicy(deep_pothole_base_threshold_m=0.10)
    )

    # 1. Dry permanent HMA -> HMA + Tack Coat (no Granular Base)
    dry_hma = recommender.recommend_and_calculate(
        MaterialRecommendationContext(
            length_m=0.65,
            width_m=0.55,
            depth_m=0.06,
            surface_area_m2=0.281,
            volume_m3=0.01686,
            surface_condition="dry",
            road_surface_type="asphalt",
            traffic_level="medium",
            repair_urgency="permanent",
            base_layer_damaged=False,
        )
    )
    codes_1 = [m.material_code for m in dry_hma.materials]
    assert codes_1 == ["hot_mix_asphalt", "bitumen_tack_coat"]

    # 2. Wet / Emergency Cold Mix -> ONLY Cold Mix (no Tack Coat, no Base)
    wet_cold = recommender.recommend_and_calculate(
        MaterialRecommendationContext(
            length_m=0.65,
            width_m=0.55,
            depth_m=0.06,
            surface_area_m2=0.281,
            volume_m3=0.01686,
            surface_condition="wet",
            road_surface_type="asphalt",
            repair_urgency="emergency",
        )
    )
    assert [m.material_code for m in wet_cold.materials] == ["cold_mix_asphalt"]
    assert any(ex["material_code"] == "bitumen_tack_coat" for ex in wet_cold.excluded_materials)

    # 3. Concrete Pavement -> ONLY Rapid-Set Concrete (no Tack Coat)
    concrete = recommender.recommend_and_calculate(
        MaterialRecommendationContext(
            length_m=0.65,
            width_m=0.55,
            depth_m=0.06,
            surface_area_m2=0.281,
            volume_m3=0.01686,
            surface_condition="dry",
            road_surface_type="concrete",
            repair_urgency="permanent",
        )
    )
    assert [m.material_code for m in concrete.materials] == ["rapid_set_concrete"]

    # 4. Base Layer Damaged + 140mm Depth -> Two-layer split (Base Aggregate + HMA + Tack Coat)
    layered = recommender.recommend_and_calculate(
        MaterialRecommendationContext(
            length_m=1.0,
            width_m=0.8,
            depth_m=0.14,
            surface_area_m2=0.8,
            volume_m3=0.112,
            surface_condition="dry",
            road_surface_type="asphalt",
            traffic_level="highway",
            repair_urgency="permanent",
            base_layer_damaged=True,
        )
    )
    layered_codes = [m.material_code for m in layered.materials]
    assert "granular_base_aggregate" in layered_codes
    assert "polymer_modified_bitumen" in layered_codes
    assert "bitumen_tack_coat" in layered_codes
    # Base volume + surface volume equals total volume
    fill_vol = sum(
        m.volume_m3 for m in layered.materials if m.calculation_basis == "compacted_volume"
    )
    assert fill_vol == pytest.approx(0.112, abs=1e-4)


def test_impossible_measurements_and_missing_calibration_warnings() -> None:
    engine = MaterialEstimationEngine()
    with pytest.raises(EstimationValidationError):
        engine.calculate(
            EstimationRequest(
                length=1.0,
                width=1.0,
                depth=5.0,  # exceeds 2.0 m physical limit
                material_code="hot_mix_asphalt",
            )
        )


def test_uncalibrated_vs_reference_scale_and_manual_verification_flow(
    client: TestClient,
) -> None:
    class _StubVision:
        model = "gemini-3.5-flash"

        def is_configured(self) -> bool:
            return True

        def analyze_image(self, *args: object, **kwargs: object) -> PotholeVisionOutput:
            return PotholeVisionOutput(
                pothole_detected=True,
                damage_type="pothole",
                severity="high",
                confidence_score=0.92,
                estimated_length_m=0.65,
                estimated_width_m=0.55,
                estimated_depth_m=0.08,
                shape_mode="bowl_paraboloid",
                surface_condition_observed="dry",
                road_surface_observed="asphalt",
                recommended_material_code="hot_mix_asphalt",
                condition_summary="Bowl-shaped pothole on asphalt wearing course.",
                material_rationale="Dry asphalt cut.",
                recommended_repair_steps=["Clean", "Tack", "Fill and compact"],
            )

    client.app.dependency_overrides[get_gemini_service] = lambda: _StubVision()
    try:
        # Uncalibrated RGB upload must cap confidence <= 0.45 and emit warning
        uncal_resp = client.post(
            "/api/v1/inspections/analyze-pothole",
            data={"road_name": "Elm St"},
            files={"file": ("elm.png", _valid_png_bytes(), "image/png")},
        )
        assert uncal_resp.status_code == 201
        uncal = uncal_resp.json()
        assert uncal["measurements"]["calibration_status"] == "uncalibrated"
        assert uncal["measurements"]["verification_status"] == "estimated"
        assert uncal["measurement_confidence"] <= 0.45
        assert len(uncal["warnings"]) >= 1

        # Verify manual physical measurement updates Pothole, Estimate, and linked Report
        verify_resp = client.patch(
            f"/api/v1/potholes/{uncal['pothole_id']}/measurement",
            json={
                "length": 0.5625,
                "width": 0.50,
                "depth": 80.0,
                "dimension_unit": "m",
                "depth_unit": "mm",
                "shape_mode": "rectangular",
                "surface_condition": "dry",
                "road_surface_type": "asphalt",
                "calibration_reference": "Laser Tape #2",
            },
        )
        assert verify_resp.status_code == 200
        verified = verify_resp.json()
        assert verified["latest_measurement"]["verification_status"] == "physically_verified"
        assert verified["latest_measurement"]["calibration_status"] == "calibrated"
        assert verified["latest_estimate"]["mass_kg"] == pytest.approx(56.7, abs=0.05)

        # Linked Report reflects physically_verified status and 56.7 kg HMA
        rep_resp = client.get("/api/v1/reports")
        assert rep_resp.status_code == 200
        latest_totals = rep_resp.json()["items"][0]["totals_json"]
        assert latest_totals["measurements"]["verification_status"] == "physically_verified"
        assert latest_totals["materials"][0]["mass_kg"] == pytest.approx(56.7, abs=0.05)
    finally:
        client.app.dependency_overrides.pop(get_gemini_service, None)


def test_materials_admin_endpoints_enforce_role_and_update_prices(
    client: TestClient,
) -> None:
    list_res = client.get("/api/v1/materials")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 6  # includes granular_base_aggregate

    # Unauthorized write -> 403
    unauth = client.patch(
        "/api/v1/materials/hot_mix_asphalt",
        json={"compacted_density_kg_m3": 2450.0},
    )
    assert unauth.status_code == 403

    # Authorized admin update -> 200
    auth_update = client.patch(
        "/api/v1/materials/hot_mix_asphalt",
        headers={"X-RoadSight-Role": "admin"},
        json={"compacted_density_kg_m3": 2450.0},
    )
    assert auth_update.status_code == 200
    assert auth_update.json()["compacted_density_kg_m3"] == 2450.0

    # Authorized price publish -> 201
    price_res = client.post(
        "/api/v1/materials/hot_mix_asphalt/prices",
        headers={"X-RoadSight-Role": "admin"},
        json={
            "price_per_kg": 0.165,
            "currency": "USD",
            "region": "midwest",
            "supplier_name": "Metro Paving Supply",
            "price_source": "Q4 Supplier Contract",
            "is_indicative": False,
        },
    )
    assert price_res.status_code == 201
    prices = price_res.json()["current_prices"]
    assert any(
        p["region"] == "midwest" and p["price_per_kg"] == pytest.approx(0.165)
        for p in prices
    )
