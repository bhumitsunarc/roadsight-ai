# RoadSight AI — UI/UX Redesign Audit & UnsLOP Direction

**Audit Date:** 2026-12-08  
**Scope:** Full frontend route inventory, component & CSS inspection, Stitch MCP status check, and UnsLOP 9-pass audit.

---

## 1. Tooling Verification

- **Google Stitch MCP:** Unavailable in this conversation session (`C:/Users/sbhum/.gemini/config/mcp_config.json` was 0 bytes at session start, and no `stitch*` MCP tools are exposed in the active tool declarations). Per explicit instruction after the user added the key locally, execution continued using the installed `unslop` skill without fabricating any Stitch tool calls or screens.
- **UnsLOP Skill:** Verified at `C:/Users/sbhum/.agents/skills/unslop/SKILL.md` (with `references/signs.md`, `references/tokens.md`, `references/visuals.md`, `references/refs.md`).

---

## 2. Actual App Router Inventory (`frontend/src/app/`)

| Route | Workspace / Component | Backend Integration | Notes |
|---|---|---|---|
| `/` | `DashboardWorkspace` | Live `/health`, `/health/database`, `/ai/status`, `/inspections` + labeled sample analytics | Root entry |
| `/dashboard` | `DashboardWorkspace` | Same as `/` | Primary operations overview |
| `/inspections` | `InspectionsWorkspace` | Live `GET/POST /inspections`, `GET /inspections/{id}`, `POST /inspections/upload` | Media intake + history + slide-over detail |
| `/potholes` | `PotholesWorkspace` | Sample fixtures (`cv_services` stub status honest) | SVG segmentation & bbox inspection canvas |
| `/measurements` | `MeasurementsWorkspace` | Sample fixtures + Redux unit system + `/estimates` handoff | Metrology table & cross-section details |
| `/estimates` | `EstimatesWorkspace` | Live `POST /api/v1/estimates/calculate` | Deterministic Python engine + Zod form |
| `/reports` | `ReportsWorkspace` | Sample fixtures + client-side CSV/JSON/Print | Engineering repair schedule sheet |
| `/road-map` | `RoadMapWorkspace` + `LeafletMapCanvas` | Live GPS-tagged `/inspections` + sample coordinates | Client-only Leaflet spatial view |
| `/ai-assistant` | `AiAssistantWorkspace` | Live `GET /ai/status`, `POST /chat`, `GET /inspections` | 3 logical agents + RAG readiness flags |
| `/projects` | `ProjectsWorkspace` | Sample fixtures | Municipal corridor & road hierarchy |
| `/settings` | `SettingsWorkspace` | Live `GET /system/info`, `/health/database`, `/ai/status` | Preferences, Clerk status, material reference |
| `/sign-in/[[...sign-in]]` | `ClerkAuthView` | Clerk Core 3 (`@clerk/nextjs@7.12.3`) + Preview fallback | Public route |
| `/sign-up/[[...sign-up]]` | `ClerkAuthView` | Clerk Core 3 (`@clerk/nextjs@7.12.3`) + Preview fallback | Public route |

---

## 3. UnsLOP Signs Audit (Before Redesign)

1. **Broken Shell Regression:** `AppShell.tsx` referenced missing `@/components/layout/mobile-nav`, omitted `Sidebar` and `MobileNav`, and passed invalid state setter; `Topbar.tsx` had duplicate imports, missing icon/component imports, and stuffed top-level route links into the header.
2. **Invalid CSS Focus Token:** `globals.css` defined `--focus-ring: color-mix(in srgb, from(var(--color-primary)), black 20%)` (invalid `from(...)` syntax inside `color-mix()`).
3. **Hardcoded Light Card Surfaces:** `StatCard.tsx` hardcoded `bg-white` / `bg-white/90 backdrop-blur-sm` and mixed `rounded-xl` vs `rounded-lg`, breaking dark mode surface layering.
4. **Template Repetition:** Every workspace repeated `PageHeader -> DemoDataBanner -> 4 equal StatCards -> Filter Card -> 7/5 cards`, with icons boxed in muted squares on every KPI card and subtle template saturation (`#F8FAFC`/`#1E40AF`).
5. **Typography & Case:** Heavy monospace (`Fira Code` `font-bold` 700) on all headings and KPIs; `uppercase` capture-source cells in tables; `uppercase tracking-wide` subheads in `ReportsWorkspace`; sub-12px `text-[10px]` / `text-[11px]` micro-labels.
6. **Copy & Chrome Noise:** Trailing periods on short card descriptions, `...` search placeholders, and repeated demo disclaimers inside every KPI card footer even when `DemoDataBanner` is already on the page.

---

## 4. UnsLOP Direction (5 Lines)

- **Product.** RoadSight AI is an engineering inspection and repair estimation platform for pavement engineers, road surveyors, and municipal maintenance planners.
- **Character.** Exact, field-tested, calm.
- **World.** Asphalt pavement, highway survey instruments, safety-amber road markings, and mineral aggregate blueprints.
- **Moments.** (1) Geospatial/CV inspection surfaces (Leaflet corridor map and interactive SVG pothole segmentation/depth frame) and (2) the lead 6-month corridor analytics chart paired with the deterministic repair quote sheet.
- **Signature.** A crisp 2px safety-amber surveyor hairline marker (`#B45309` light / `#F59E0B` dark) paired with `Fira Code` tabular coordinate & metric stamps.

---

## 5. Final Implementation & Verification (2026-12-08)

- **Top-Navbar-Only Shell:** Removed `Sidebar.tsx` per user direction. Implemented a sticky two-band top navigation header in `Topbar.tsx` + `nav-items.ts` (utility bar with RoadSight AI mark, breadcrumbs, live API/Gemini status pill, quick `Upload` action, `ThemeToggle`, `NotificationsPopover`, and `AuthBadge`; horizontal 10-route navigation bar on `lg+` with 2px safety-amber bottom indicator; `MobileNav` sheet drawer for `< lg` screens).
- **Verification Results:**
  - `npx tsc --noEmit`: 0 errors
  - `npm run lint`: No ESLint warnings or errors
  - `npm test` (`vitest run`): 4 test files / 14 tests passed
  - `npm run build`: Compiled and built all 14 routes cleanly (`.env` loaded)

