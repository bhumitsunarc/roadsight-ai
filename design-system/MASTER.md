# RoadSight AI — Design System (`MASTER.md`)

**Version:** 2.0 (UnsLOP Engineering Redesign — 2026-12-08)  
**Product:** RoadSight AI — Road Inspection & Repair Intelligence Platform  
**Direction:** Exact, field-tested, calm — grounded in asphalt pavement, highway survey instruments, and safety-amber road markings.

---

## 1. Visual Direction & Surfaces

- **World & Neutrals:** Mineral graphite and milled asphalt neutrals rather than generic blue-tinted AI SaaS cards or purple/neon gradients.
- **Quiet Chrome:** Navigation, surfaces, and controls stay neutral with 1px hairlines (`rgba(20, 23, 28, 0.10)` light / `rgba(237, 240, 245, 0.10)` dark).
- **Signature Detail:** 2px safety-amber surveyor hairline (`--color-accent`) marking active rails, primary calibration accents, and critical survey callouts, paired with `Fira Code` tabular numeric stamps.
- **No Slop:** Zero hue-to-hue gradients, zero gradient text, zero colored glows or glassmorphism blur cards, zero emoji UI icons.

---

## 2. Color Palette (WCAG AA Compliant)

### Light Mode (Survey Paper & Mineral Asphalt)
| Token | Value | Usage |
|---|---|---|
| `--color-background` | `#F6F7F8` | Page canvas |
| `--color-card` | `#FFFFFF` | Primary cards, tables, panels |
| `--color-raised` | `#EEF0F3` | Active rows, inset controls, raised headers |
| `--color-foreground` | `#14171C` | Primary ink |
| `--color-muted` | `#ECEFF3` | Subtle wells, secondary pills |
| `--color-muted-foreground` | `#525B68` | Secondary labels & metadata (~6.7:1 on white) |
| `--color-border` | `#DCE0E6` | 1px hairlines & table dividers |
| `--color-input` | `#C4CBD4` | Form input borders |
| `--color-primary` | `#1B3B6F` | Survey navy primary action & active links |
| `--color-on-primary` | `#FFFFFF` | Text on primary surface (10.6:1 contrast) |
| `--color-secondary` | `#274C87` | Secondary emphasis |
| `--color-on-secondary` | `#FFFFFF` | Text on secondary |
| `--color-accent` | `#B45309` | Highway amber accent (5.02:1 with `#FFFFFF`) |
| `--color-on-accent` | `#FFFFFF` | Text on accent |
| `--color-destructive` | `#B91C1C` | Critical alerts & validation errors |
| `--color-on-destructive` | `#FFFFFF` | Text on destructive |
| `--color-ring` | `#1B3B6F` | Keyboard focus-visible outline |

### Dark Mode (Night-Shift Asphalt Graphite)
| Token | Value | Usage |
|---|---|---|
| `--color-sidebar` | `#0D0F12` | Deepest navigation rail |
| `--color-background` | `#121519` | Page canvas |
| `--color-card` | `#181C22` | Cards, tables, inspector sheets |
| `--color-raised` | `#21262E` | Raised rows, inputs, active surfaces |
| `--color-foreground` | `#EDF0F5` | Primary ink |
| `--color-muted` | `#1E232B` | Subtle wells |
| `--color-muted-foreground` | `#9AA3B2` | Secondary labels & metadata (~6.5:1 on card) |
| `--color-border` | `#2A303B` | 1px dark hairlines |
| `--color-input` | `#363E4C` | Form input borders |
| `--color-primary` | `#5B93E6` | Survey blue primary action & links |
| `--color-on-primary` | `#0D0F12` | Text on primary |
| `--color-secondary` | `#252C37` | Secondary button fill |
| `--color-on-secondary` | `#EDF0F5` | Text on secondary |
| `--color-accent` | `#F59E0B` | Highway amber accent |
| `--color-on-accent` | `#121519` | Text on accent (>9:1 contrast) |
| `--color-destructive` | `#EF4444` | Critical alerts & validation errors |
| `--color-on-destructive` | `#121519` | Text on destructive |
| `--color-ring` | `#7AA8F2` | Keyboard focus-visible outline |

---

## 3. Typography System

- **Heading (`--font-heading`):** `Plus Jakarta Sans` — weights `500` and `600` (no 700–900 weights, no uppercase tracked labels).
- **Body (`--font-body`):** `Fira Sans` — weights `400` and `500` for body copy, tables, and controls.
- **Monospace (`--font-mono`):** `Fira Code` — strictly for coordinates, dimensions, IDs, formulas, and `tabular-nums` figures.
- **Scale & Case:**
  - Page title: `24px`–`28px`, weight `600`, `tracking-tight`, sentence case
  - Section / card title: `15px`–`16px`, weight `600`, sentence case
  - Body & nav labels: `13px`–`14px`, weight `400`–`500`, sentence case
  - Meta & table headers: `12px`, weight `500`, sentence case (no `uppercase tracking-widest`)
  - KPI figures: `24px`–`28px`, weight `600`, `font-mono tabular-nums`

---

## 4. Spacing, Radii, Icons & Elevation

- **4px Rhythm:** `4, 8, 12, 16, 20, 24, 32, 48` px (`p-4`/`p-5` cards, `gap-4` grids, `h-9` nav rows, `44px` touch targets on mobile).
- **Nested Radius:** Panels `12px` (`rounded-xl`), cards/tables `8px` (`rounded-lg`), controls/inputs/buttons `6px` (`rounded-md`), badges/keycaps `4px` (`rounded`).
- **Icons:** `lucide-react` exclusively, consistent `size-4` (`16px`) and `strokeWidth={1.75}` (`1.5`–`1.75`) inheriting text role color; zero emojis.
- **Elevation:** Light mode uses subtle `0 1px 2px rgba(20, 23, 28, 0.05)` and `0 8px 24px rgba(20, 23, 28, 0.08)` for popovers/dialogs; dark mode uses surface step contrast and 1px hairlines.

---

## 5. Layout Composition & Motion

- **App Shell (Top-Navbar-Only):** Sticky two-band top navigation header — upper utility band (`56px` height) with flat RoadSight AI brand mark, breadcrumbs, live API/Gemini status indicator, quick `Upload` button, theme toggle, notifications, and Clerk/Preview auth badge; lower horizontal navigation rail (`44px` height on `lg+`) housing all 10 workspace links with a 2px safety-amber bottom active indicator. Below `lg` (`375px` / `768px`), the navigation collapses cleanly into the `MobileNav` slide-over drawer (`44px` touch rows). No persistent left sidebar.
- **Distinctive Page Compositions:** No repetitive 4-card grids on every route:
  - `/dashboard`: Compact KPI bar + 8/4 asymmetric split (dominant trend chart + live telemetry rail) + recent inspections ledger.
  - `/inspections`: 5/7 media intake dropzone + searchable inspection ledger & slide-over detail sheet.
  - `/potholes`: Interactive SVG segmentation/bounding-box canvas stage + defect ledger.
  - `/measurements`: Compact metrology strip + dimension ledger with estimator handoff.
  - `/estimates`: Precision geometry/material calculator + itemized engineering quote receipt.
  - `/reports`: Selector list + print-ready engineering repair schedule sheet.
  - `/road-map`: 2/3 Leaflet spatial map + 1/3 coordinate inspector list.
  - `/ai-assistant`: Compact readiness bar + agent/context configuration rail + engineering chat transcript.
  - `/projects`: Compact network strip + project-to-corridor hierarchy tables.
  - `/settings`: Preferences + Clerk auth posture + live backend/CV/material diagnostic tables.
- **Motion:** Single ease curve `cubic-bezier(0.22, 1, 0.36, 1)`, `150ms` transitions on `color, background-color, border-color, opacity, transform` only, and full `prefers-reduced-motion` compliance.
