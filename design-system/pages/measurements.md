# Measurements Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/measurements`
> **Page Type:** Geometric Metrology & Calibration Table

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Primary View:** High-density metrology table with filter controls (methodology, calibration status, verification status) + side/bottom summary breakdown card.

### Typography & Numeric Overrides
- **Mandatory `tabular-nums`:** Length (`m`), Width (`m`), Depth (`m`), Surface Area (`m²`), Volume (`m³`), Pixel GSD (`mm`), and Confidence (`%`) columns MUST render in `Fira Code` (`font-mono tabular-nums text-right`).

### Truthfulness & Status Overrides
- **Verification Distinction:** Visually separate `physically_verified` (green badge + `CheckCircle2`) from `estimated` (amber badge + `Clock`), and `calibrated` vs `uncalibrated` camera status.
- **Demo Data Label:** Display an explicit `"Demo / Sample Data"` notice explaining that automated Depth Anything V2 / OpenCV calibration is prepared via service interfaces and not yet active.
