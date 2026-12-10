"""Deterministic unit tests for MaterialEstimationEngine, units, and depth integration."""

from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.services.estimation import (
    DepthIntegrationError,
    EstimationRequest,
    MaterialEstimationEngine,
    UnknownMaterialError,
    integrate_depth_grid,
)
from app.services.estimation.units import (
    UnitConversionError,
    convert_density_to_kg_m3,
    convert_length_to_meters,
    convert_price_to_per_kg,
)


def test_rectangular_and_elliptical_deterministic_math() -> None:
    engine = MaterialEstimationEngine()

    # 2.0m x 1.0m x 0.1m = 0.2 m3; HMA: density=2400, compaction=0%, wastage=5%, price=$0.14/kg
    rect = engine.calculate(
        EstimationRequest(
            length=2.0,
            width=1.0,
            depth=0.1,
            shape_mode="rectangular",
            material_code="hot_mix_asphalt",
        )
    )
    expected_vol = 0.2
    expected_base_mass = expected_vol * 2400.0  # 480.0 kg
    expected_factor = 1.05  # 5% explicit wastage/overfill allowance; no redundant compaction
    expected_mass = expected_base_mass * expected_factor  # 504.0 kg
    expected_cost = round(expected_mass * 0.14, 2)  # 70.56

    assert rect.volume_m3 == pytest.approx(expected_vol, rel=1e-6)
    assert rect.base_mass_kg == pytest.approx(expected_base_mass, rel=1e-6)
    assert rect.applicable_allowance_factor == pytest.approx(expected_factor, rel=1e-6)
    assert rect.mass_kg == pytest.approx(expected_mass, rel=1e-6)
    assert rect.mass_tonnes == pytest.approx(expected_mass / 1000.0, rel=1e-6)
    assert rect.estimated_cost == expected_cost
    assert rect.breakdown["deterministic_engine"] is True
    assert rect.breakdown["llm_involved"] is False

    ellip = engine.calculate(
        EstimationRequest(
            length=2.0,
            width=1.0,
            depth=0.1,
            shape_mode="elliptical",
            material_code="hot_mix_asphalt",
        )
    )
    expected_ellip_vol = (math.pi / 4.0) * 2.0 * 1.0 * 0.1
    assert ellip.volume_m3 == pytest.approx(expected_ellip_vol, abs=1e-6)
    assert ellip.base_mass_kg == pytest.approx(expected_ellip_vol * 2400.0, abs=1e-3)


def test_all_unit_conversions_length_density_and_price() -> None:
    assert convert_length_to_meters(500.0, "mm") == pytest.approx(0.5)
    assert convert_length_to_meters(50.0, "cm") == pytest.approx(0.5)
    assert convert_length_to_meters(1.0, "m") == pytest.approx(1.0)
    assert convert_length_to_meters(10.0, "in") == pytest.approx(0.254)
    assert convert_length_to_meters(2.0, "ft") == pytest.approx(0.6096)

    assert convert_density_to_kg_m3(2.35, "g/cm3") == pytest.approx(2350.0)
    assert convert_density_to_kg_m3(2.35, "t/m3") == pytest.approx(2350.0)
    assert convert_density_to_kg_m3(145.0, "lb/ft3") == pytest.approx(145.0 * 16.01846337396)

    assert convert_price_to_per_kg(140.0, "per_tonne") == pytest.approx(0.14)
    assert convert_price_to_per_kg(0.5, "per_lb") == pytest.approx(0.5 * 2.20462262185)

    # Mixed per-axis units + g/cm3 + per_tonne inside Engine
    engine = MaterialEstimationEngine()
    res = engine.calculate(
        EstimationRequest(
            length=2.0,
            length_unit="ft",
            width=24.0,
            width_unit="in",
            depth=50.0,
            depth_unit="mm",
            material_code="custom_asphalt",
            compacted_density=2.4,
            density_unit="g/cm3",
            material_price=180.0,
            price_unit="per_tonne",
            compaction_allowance_pct=12.0,
            wastage_allowance_pct=8.0,
        )
    )
    assert res.normalized_dimensions_m.length_m == pytest.approx(2.0 * 0.3048, abs=1e-6)
    assert res.normalized_dimensions_m.width_m == pytest.approx(24.0 * 0.0254, abs=1e-6)
    assert res.normalized_dimensions_m.depth_m == pytest.approx(0.05, abs=1e-6)
    assert res.compacted_density_kg_m3 == pytest.approx(2400.0)
    assert res.price_per_kg == pytest.approx(0.18)
    assert res.applicable_allowance_factor == pytest.approx(1.12 * 1.08, abs=1e-6)


def test_pixel_depth_grid_integration_with_mask_and_engine() -> None:
    # 3x3 grid, pixel_gsd_mm = 100mm -> pixel_size = 0.1m -> cell_area = 0.01 m2
    depth_grid = [
        [0.01, 0.05, 0.02],
        [0.04, 0.10, 0.06],
        [0.00, 0.03, 0.09],
    ]
    mask = [
        [False, True, False],
        [True, True, True],
        [False, False, False],
    ]
    # Masked depths: 0.05 + 0.04 + 0.10 + 0.06 = 0.25 m; volume = 0.25 * 0.01 = 0.0025 m3
    integrated = integrate_depth_grid(depth_grid, pixel_gsd_mm=100.0, mask=mask)
    assert integrated.masked_cell_count == 4
    assert integrated.surface_area_m2 == pytest.approx(0.04)
    assert integrated.volume_m3 == pytest.approx(0.0025)
    assert integrated.max_depth_m == pytest.approx(0.10)
    assert integrated.mean_depth_m == pytest.approx(0.25 / 4.0)
    # Bounding rows: 0..1 (2 cells = 0.2m), cols: 0..2 (3 cells = 0.3m)
    assert integrated.bounding_length_m == pytest.approx(0.3)
    assert integrated.bounding_width_m == pytest.approx(0.2)

    engine = MaterialEstimationEngine()
    res = engine.calculate(
        EstimationRequest(
            shape_mode="pixel_depth_grid",
            depth_grid_m=depth_grid,
            mask_grid=mask,
            pixel_gsd_mm=100.0,
            material_code="cold_mix_asphalt",
        )
    )
    assert res.volume_m3 == pytest.approx(0.0025)
    assert res.normalized_dimensions_m.length_m == pytest.approx(0.3)
    assert res.normalized_dimensions_m.width_m == pytest.approx(0.2)
    assert res.normalized_dimensions_m.depth_m == pytest.approx(0.10)
    assert res.breakdown["pixel_depth_integration"]["masked_cell_count"] == 4


def test_verification_status_flag_and_calibration_reference_preserved() -> None:
    engine = MaterialEstimationEngine()

    est = engine.calculate(
        EstimationRequest(
            length=1.0,
            width=0.5,
            depth=0.05,
            measurement_verification_status="estimated",
        )
    )
    verified = engine.calculate(
        EstimationRequest(
            length=1.0,
            width=0.5,
            depth=0.05,
            measurement_verification_status="physically_verified",
            calibration_reference="Laser-Gauge-A1",
        )
    )

    assert est.measurement_verification_status == "estimated"
    assert any("estimated" in a.lower() for a in est.assumptions)

    assert verified.measurement_verification_status == "physically_verified"
    assert verified.calibration_reference == "Laser-Gauge-A1"
    assert verified.breakdown["measurement_verification_status"] == "physically_verified"
    assert any("physically_verified" in a and "Laser-Gauge-A1" in a for a in verified.assumptions)


def test_invalid_inputs_and_errors_rejected() -> None:
    engine = MaterialEstimationEngine()

    with pytest.raises(ValidationError):
        EstimationRequest(length=-1.0, width=1.0, depth=0.1)

    with pytest.raises(ValidationError):
        EstimationRequest(length=0.0, width=1.0, depth=0.1)

    with pytest.raises(ValidationError):
        EstimationRequest(shape_mode="rectangular", length=1.0, width=1.0)

    with pytest.raises(ValidationError):
        EstimationRequest(shape_mode="pixel_depth_grid", depth_grid_m=[[0.1]])

    with pytest.raises(UnknownMaterialError):
        engine.calculate(
            EstimationRequest(
                length=1.0,
                width=1.0,
                depth=0.1,
                material_code="unobtainium_pavement",
            )
        )

    with pytest.raises(UnitConversionError):
        convert_length_to_meters(1.0, "km")

    with pytest.raises(DepthIntegrationError):
        integrate_depth_grid([[0.05, 0.05]], pixel_gsd_mm=10.0, mask=[[False, False]])

    with pytest.raises(DepthIntegrationError):
        integrate_depth_grid([[0.05, -0.01]], pixel_gsd_mm=10.0)

    with pytest.raises(DepthIntegrationError):
        integrate_depth_grid([[0.05], [0.05, 0.05]], pixel_gsd_mm=10.0)


def test_small_positive_dimensions_preserve_non_zero_precision() -> None:
    engine = MaterialEstimationEngine()

    small_rect = engine.calculate(
        EstimationRequest(
            length=1.0,
            length_unit="cm",
            width=1.0,
            width_unit="cm",
            depth=4.0,
            depth_unit="mm",
            material_code="hot_mix_asphalt",
        )
    )
    assert small_rect.normalized_dimensions_m.length_m == pytest.approx(0.01)
    assert small_rect.normalized_dimensions_m.width_m == pytest.approx(0.01)
    assert small_rect.normalized_dimensions_m.depth_m == pytest.approx(0.004)
    assert small_rect.volume_m3 > 0
    assert small_rect.volume_m3 == pytest.approx(4e-7, rel=1e-5)
    assert small_rect.base_mass_kg > 0
    assert small_rect.mass_kg > 0
    assert small_rect.mass_tonnes > 0

    mm_cube = engine.calculate(
        EstimationRequest(
            length=1.0,
            width=1.0,
            depth=1.0,
            dimension_unit="mm",
            material_code="hot_mix_asphalt",
        )
    )
    assert mm_cube.volume_m3 > 0
    assert mm_cube.volume_m3 == pytest.approx(1e-9, rel=1e-5)
    assert mm_cube.base_mass_kg > 0
    assert mm_cube.mass_kg > 0
    assert mm_cube.mass_tonnes > 0

    tiny_grid = engine.calculate(
        EstimationRequest(
            shape_mode="pixel_depth_grid",
            depth_grid_m=[[0.01]],
            pixel_gsd_mm=1.0,
            material_code="hot_mix_asphalt",
        )
    )
    assert tiny_grid.volume_m3 > 0
    assert tiny_grid.volume_m3 == pytest.approx(1e-8, rel=1e-5)
    assert tiny_grid.mass_kg > 0
    assert tiny_grid.mass_tonnes > 0
