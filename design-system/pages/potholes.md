# Potholes Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/potholes`
> **Page Type:** Defect Catalog & Visual Overlay Inspector

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Split Inspector:** `7/5` split on desktop — filterable pothole records table/cards (`lg:col-span-7`) paired with a visual defect & SVG segmentation overlay preview panel (`lg:col-span-5`).

### Truthfulness & Status Overrides
- **Mandatory Demo Banner:** Because YOLO detection & SAM/OpenCV segmentation (`PotholeDetectionService`, `PotholeSegmentationService`) are unintegrated stubs in Phase 1, display a persistent `"Demo / Sample Data — CV Detection Not Integrated"` banner at the top of the workspace.
- **Overlay Toggle:** Provide an interactive SVG segmentation polygon overlay toggle on sample road inspection frames clearly labeled as an illustrative visual placeholder.

### Component Overrides
- Severity badges (`critical`, `high`, `medium`, `low`) always pair Lucide icon + text label + color token.
