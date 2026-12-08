# Road Map Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/road-map`
> **Page Type:** Geospatial GIS Defect Explorer

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Filter + Map Split:** Top filter toolbar (severity, road corridor, data source) above a `8/4` split (`lg:col-span-8` Leaflet map container `h-[420px] md:h-[540px]`, `lg:col-span-4` selected marker & coordinate list panel).

### Map & Accessibility Overrides
- **SSR-Safe Leaflet:** Mount vanilla `leaflet` inside `next/dynamic(..., { ssr: false })` with `map.remove()` cleanup on unmount; never use `react-leaflet`.
- **Markers:** Color-coded `L.divIcon` SVG pins paired with popup severity labels, GPS coordinates (`font-mono`), and source tag (`Live Inspection` vs `Demo / Sample Data`).
- **Keyboard Fallback:** Every map marker also appears in the adjacent list panel so keyboard-only and screen-reader users can inspect every coordinate without dragging the map canvas.
