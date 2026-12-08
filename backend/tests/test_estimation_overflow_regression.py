"""Regression tests for float64 overflow handling in MaterialEstimationEngine and estimates API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.estimation import (
    EstimationRequest,
    EstimationValidationError,
    MaterialEstimationEngine,
)


@pytest.mark.parametrize(
    "payload",
    [
        {"length": 1e308, "width": 1e308, "depth": 1e308},
        {"length": 1e150, "width": 1e150, "depth": 1e150},
        {"length": 10.0, "width": 10.0, "depth": 10.0, "compacted_density": 1e308},
        {"length": 10.0, "width": 10.0, "depth": 10.0, "material_price": 1e308},
        {
            "shape_mode": "pixel_depth_grid",
            "depth_grid_m": [[1e308]],
            "pixel_gsd_mm": 1e308,
        },
    ],
)
def test_overflowing_inputs_return_422_validation_error_never_500_or_null(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    response = client.post("/api/v1/estimates/calculate", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "req_kwargs",
    [
        {"length": 1e308, "width": 1e308, "depth": 1e308},
        {"length": 10.0, "width": 10.0, "depth": 10.0, "compacted_density": 1e308},
        {"length": 10.0, "width": 10.0, "depth": 10.0, "material_price": 1e308},
        {
            "shape_mode": "pixel_depth_grid",
            "depth_grid_m": [[1e308]],
            "pixel_gsd_mm": 1e308,
        },
    ],
)
def test_engine_raises_estimation_validation_error_on_numeric_overflow(
    req_kwargs: dict[str, object],
) -> None:
    engine = MaterialEstimationEngine()
    request = EstimationRequest(**req_kwargs)  # type: ignore[arg-type]
    with pytest.raises(EstimationValidationError):
        engine.calculate(request)
