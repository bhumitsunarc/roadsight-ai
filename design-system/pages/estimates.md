# Estimates Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/estimates`
> **Page Type:** Interactive Deterministic Estimation Studio

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Interactive Studio Split:** Asymmetric `6/6` or `5/7` two-column studio on desktop (`lg:col-span-5` React Hook Form + Zod inputs, `lg:col-span-7` live deterministic breakdown, formula trace, assumptions list, and cost card).

### Component Overrides
- **Per-Axis Unit Controls:** Allow independent unit selectors (`mm`, `cm`, `m`, `in`, `ft`) for length, width, and depth alongside `rectangular` / `elliptical` shape mode and `estimated` / `physically_verified` verification toggle.
- **Deterministic Traceability:** Display step-by-step intermediate values (`normalized_dimensions_m`, `volume_m3`, `base_mass_kg`, `applicable_allowance_factor`, `mass_kg`, `mass_tonnes`, `price_per_kg`, `estimated_cost`) in `Fira Code` `tabular-nums`, plus explicit `"Deterministic Python Engine — Zero LLM Math"` badge.
- **Export Action:** Provide a working client-side quote export (JSON/CSV download or clipboard copy) with Sonner toast confirmation.
