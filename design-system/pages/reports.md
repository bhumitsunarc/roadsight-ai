# Reports Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/reports`
> **Page Type:** Engineering Summary & Export Workspace

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Document & Summary Split:** Report selector/table (`lg:col-span-4`) + formatted inspection & material summary preview (`lg:col-span-8`) styled for crisp screen reading and `@media print` output.

### Component & Print Overrides
- **Export Foundations:** Provide working client-side **Print / Save PDF** (`window.print()` with `@media print` hiding sidebar/topbar chrome) and **Export CSV (Excel-compatible)** download generating structured pothole/material rows.
- **Demo Data Label:** Mark sample inspection report summaries clearly with `"Demo / Sample Data"`.
