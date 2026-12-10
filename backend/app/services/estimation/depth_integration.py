"""Pixel-level depth integration for irregular pothole volume estimation."""

from __future__ import annotations

import math
from collections.abc import Sequence

from pydantic import BaseModel, Field

from app.core.exceptions import ValidationAppError


class DepthIntegrationError(ValidationAppError, ValueError):
    """Raised when a depth grid or segmentation mask is malformed."""


class DepthIntegrationResult(BaseModel):
    """Output metrics from deterministic 2D pixel depth integration."""

    volume_m3: float = Field(gt=0)
    surface_area_m2: float = Field(gt=0)
    bounding_length_m: float = Field(gt=0)
    bounding_width_m: float = Field(gt=0)
    max_depth_m: float = Field(gt=0)
    mean_depth_m: float = Field(gt=0)
    cell_area_m2: float = Field(gt=0)
    pixel_gsd_mm: float = Field(gt=0)
    grid_rows: int = Field(ge=1)
    grid_cols: int = Field(ge=1)
    total_cells: int = Field(ge=1)
    masked_cell_count: int = Field(ge=1)


def integrate_depth_grid(
    depth_grid_m: Sequence[Sequence[float]],
    pixel_gsd_mm: float,
    mask: Sequence[Sequence[bool]] | None = None,
) -> DepthIntegrationResult:
    """Integrate a 2D depth grid (meters per pixel) over an optional boolean mask.

    Each masked pixel contributes ``depth_m * (pixel_gsd_mm / 1000.0) ** 2`` to total volume.
    """
    if isinstance(pixel_gsd_mm, bool) or not isinstance(pixel_gsd_mm, (int, float)):
        raise DepthIntegrationError(
            "pixel_gsd_mm must be a positive number.",
            details={"field": "pixel_gsd_mm", "value": repr(pixel_gsd_mm)},
        )
    gsd_mm = float(pixel_gsd_mm)
    if not math.isfinite(gsd_mm) or gsd_mm <= 0:
        raise DepthIntegrationError(
            "pixel_gsd_mm must be finite and greater than 0.",
            details={"field": "pixel_gsd_mm", "value": gsd_mm},
        )

    if not depth_grid_m:
        raise DepthIntegrationError(
            "depth_grid_m must be a non-empty 2D grid.",
            details={"field": "depth_grid_m"},
        )

    rows = len(depth_grid_m)
    cols = len(depth_grid_m[0]) if depth_grid_m[0] is not None else 0
    if cols == 0:
        raise DepthIntegrationError(
            "depth_grid_m rows must be non-empty.",
            details={"field": "depth_grid_m"},
        )

    if mask is not None and len(mask) != rows:
        raise DepthIntegrationError(
            "mask row count must match depth_grid_m row count.",
            details={"depth_rows": rows, "mask_rows": len(mask)},
        )

    pixel_size_m = gsd_mm / 1000.0
    if not math.isfinite(pixel_size_m):
        raise DepthIntegrationError(
            "Computed pixel size overflows float64 limits for the given pixel_gsd_mm.",
            details={"field": "pixel_gsd_mm", "pixel_gsd_mm": gsd_mm},
        )
    cell_area_m2 = pixel_size_m * pixel_size_m
    if not math.isfinite(cell_area_m2):
        raise DepthIntegrationError(
            "Computed pixel_area_m2 overflows float64 limits for the given pixel_gsd_mm.",
            details={"field": "pixel_area_m2", "pixel_gsd_mm": gsd_mm},
        )
    if cell_area_m2 <= 0:
        raise DepthIntegrationError(
            "Computed pixel_area_m2 must be greater than 0.",
            details={"field": "pixel_area_m2", "pixel_gsd_mm": gsd_mm},
        )

    total_depth_sum = 0.0
    max_depth_m = 0.0
    masked_count = 0
    min_row = rows
    max_row = -1
    min_col = cols
    max_col = -1

    for r_idx, row in enumerate(depth_grid_m):
        if len(row) != cols:
            raise DepthIntegrationError(
                "depth_grid_m must be a rectangular 2D grid with uniform row lengths.",
                details={"row_index": r_idx, "expected_cols": cols, "actual_cols": len(row)},
            )
        if mask is not None and len(mask[r_idx]) != cols:
            raise DepthIntegrationError(
                "mask row lengths must match depth_grid_m row lengths.",
                details={
                    "row_index": r_idx,
                    "expected_cols": cols,
                    "actual_cols": len(mask[r_idx]),
                },
            )

        for c_idx, raw_depth in enumerate(row):
            if isinstance(raw_depth, bool) or not isinstance(raw_depth, (int, float)):
                raise DepthIntegrationError(
                    "All depth_grid_m values must be numeric.",
                    details={"row": r_idx, "col": c_idx, "value": repr(raw_depth)},
                )
            depth_val = float(raw_depth)
            if not math.isfinite(depth_val) or depth_val < 0:
                raise DepthIntegrationError(
                    "All depth_grid_m values must be finite and >= 0.",
                    details={"row": r_idx, "col": c_idx, "value": depth_val},
                )

            included = True if mask is None else bool(mask[r_idx][c_idx])
            if not included:
                continue

            masked_count += 1
            total_depth_sum += depth_val
            if not math.isfinite(total_depth_sum):
                raise DepthIntegrationError(
                    "Accumulated depth sum overflows float64 limits.",
                    details={"row": r_idx, "col": c_idx},
                )
            if depth_val > max_depth_m:
                max_depth_m = depth_val
            if r_idx < min_row:
                min_row = r_idx
            if r_idx > max_row:
                max_row = r_idx
            if c_idx < min_col:
                min_col = c_idx
            if c_idx > max_col:
                max_col = c_idx

    if masked_count == 0:
        raise DepthIntegrationError(
            "At least one masked pixel is required for depth integration.",
            details={"masked_cell_count": 0},
        )

    volume_m3 = total_depth_sum * cell_area_m2
    if not math.isfinite(volume_m3):
        raise DepthIntegrationError(
            "Computed volume_m3 overflows float64 limits.",
            details={"field": "volume_m3"},
        )
    if volume_m3 <= 0 or max_depth_m <= 0:
        raise DepthIntegrationError(
            "Integrated depth volume must be greater than 0.",
            details={"volume_m3": volume_m3, "max_depth_m": max_depth_m},
        )

    surface_area_m2 = masked_count * cell_area_m2
    bounding_rows = (max_row - min_row) + 1
    bounding_cols = (max_col - min_col) + 1
    bounding_length_m = max(bounding_rows, bounding_cols) * pixel_size_m
    bounding_width_m = min(bounding_rows, bounding_cols) * pixel_size_m
    mean_depth_m = total_depth_sum / masked_count

    for field_name, computed_value in (
        ("pixel_area_m2", cell_area_m2),
        ("surface_area_m2", surface_area_m2),
        ("volume_m3", volume_m3),
        ("length_m", bounding_length_m),
        ("width_m", bounding_width_m),
        ("max_depth_m", max_depth_m),
        ("mean_depth_m", mean_depth_m),
    ):
        if not math.isfinite(computed_value):
            raise DepthIntegrationError(
                f"Computed {field_name} overflows float64 limits (non-finite value).",
                details={"field": field_name},
            )

    return DepthIntegrationResult(
        volume_m3=volume_m3,
        surface_area_m2=surface_area_m2,
        bounding_length_m=bounding_length_m,
        bounding_width_m=bounding_width_m,
        max_depth_m=max_depth_m,
        mean_depth_m=mean_depth_m,
        cell_area_m2=cell_area_m2,
        pixel_gsd_mm=gsd_mm,
        grid_rows=rows,
        grid_cols=cols,
        total_cells=rows * cols,
        masked_cell_count=masked_count,
    )


class CrossSectionIntegrationResult(BaseModel):
    """Output of trapezoidal cross-sectional pothole profile integration."""

    volume_m3: float = Field(gt=0)
    surface_area_m2: float = Field(gt=0)
    length_m: float = Field(gt=0)
    max_width_m: float = Field(gt=0)
    max_depth_m: float = Field(gt=0)
    mean_depth_m: float = Field(gt=0)
    station_count: int = Field(ge=2)


def integrate_cross_sections(
    station_positions_m: Sequence[float],
    widths_m: Sequence[float],
    mean_depths_m: Sequence[float],
) -> CrossSectionIntegrationResult:
    """Integrate irregular pothole volume via trapezoidal rule across longitudinal stations.

    At each station ``i`` along the pothole length, ``area_i = widths_m[i] * mean_depths_m[i]``
    gives cross-sectional area, and trapezoidal integration over ``station_positions_m`` yields
    volume without assuming a uniform cylinder or rectangular prism.
    """
    n = len(station_positions_m)
    if n < 2 or len(widths_m) != n or len(mean_depths_m) != n:
        raise DepthIntegrationError(
            "Cross-sectional integration requires >= 2 matching stations, widths, and depths.",
            details={"stations": n, "widths": len(widths_m), "depths": len(mean_depths_m)},
        )

    positions = [float(p) for p in station_positions_m]
    widths = [float(w) for w in widths_m]
    depths = [float(d) for d in mean_depths_m]

    for idx in range(n):
        all_finite = (
            math.isfinite(positions[idx])
            and math.isfinite(widths[idx])
            and math.isfinite(depths[idx])
        )
        if not all_finite:
            raise DepthIntegrationError("All cross-section values must be finite numbers.")
        if widths[idx] < 0 or depths[idx] < 0:
            raise DepthIntegrationError("Cross-section widths and depths must be >= 0.")
        if idx > 0 and positions[idx] <= positions[idx - 1]:
            raise DepthIntegrationError("station_positions_m must be strictly increasing.")

    volume_m3 = 0.0
    surface_area_m2 = 0.0
    for idx in range(1, n):
        dx = positions[idx] - positions[idx - 1]
        cs_prev = widths[idx - 1] * depths[idx - 1]
        cs_curr = widths[idx] * depths[idx]
        volume_m3 += 0.5 * (cs_prev + cs_curr) * dx
        surface_area_m2 += 0.5 * (widths[idx - 1] + widths[idx]) * dx

    length_m = positions[-1] - positions[0]
    max_width_m = max(widths)
    max_depth_m = max(depths)

    if volume_m3 <= 0 or surface_area_m2 <= 0 or max_depth_m <= 0:
        raise DepthIntegrationError(
            "Cross-sectional pothole volume and area must be greater than 0."
        )

    mean_depth_m = volume_m3 / surface_area_m2
    return CrossSectionIntegrationResult(
        volume_m3=volume_m3,
        surface_area_m2=surface_area_m2,
        length_m=length_m,
        max_width_m=max_width_m,
        max_depth_m=max_depth_m,
        mean_depth_m=mean_depth_m,
        station_count=n,
    )
