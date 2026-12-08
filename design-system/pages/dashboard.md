# Dashboard Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/dashboard` (and `/`)
> **Page Type:** Operational Analytics Dashboard

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace grid (`12-column` grid, `gap-4`).
- **Top Strip:** 4-column KPI stat row (`grid-cols-1 sm:grid-cols-2 xl:grid-cols-4`).
- **Analytical Tier:** Asymmetric `7/5` split (`lg:col-span-7` inspection & tonnage trend Recharts area/bar charts, `lg:col-span-5` live subsystem health & AI readiness panel).
- **Operational Tier:** Full-width recent inspections table + quick `"New Inspection"` primary CTA.

### Spacing & Density Overrides
- **Content Density:** High (`8/10`) — compact `p-4` KPI cards and `13px` table rows to maximize above-the-fold visibility.

### Data & Truthfulness Overrides
- **Live vs Demo Separation:** Backend health (`/api/v1/health`, `/api/v1/health/database`), AI status (`/api/v1/ai/status`), and recent inspections (`/api/v1/inspections`) render live API state; monthly trend series and aggregate pothole KPIs carry an explicit `"Demo / Sample Data"` badge when live inspection records are empty.

### Component Overrides
- Chart tooltips use solid `bg-card border border-border` with `font-mono tabular-nums`; line charts use distinct dash patterns alongside color.
