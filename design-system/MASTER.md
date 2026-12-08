# RoadSight AI — Design System Master Specification (`MASTER.md`)

> **Hierarchy:** When building a specific page, check `design-system/pages/[page-name].md` first.
> Rules in a page override file take precedence for that page; all other rules inherit strictly from this `MASTER.md`.
> **Origin:** Generated via UI/UX Pro Max (`search.py --design-system --persist --density 8 --motion 2 --variance 6 -p "RoadSight AI"`) and normalized with WCAG AA contrast verification and Unslop engineering standards.

---

## 1. Product & Visual Direction

- **Product:** RoadSight AI — *"See the Damage. Measure the Impact. Plan the Repair."*
- **Domain:** Civil infrastructure analytics, AI-assisted road surface inspection, pothole geometry measurement, deterministic repair material estimation, and municipal/DOT reporting SaaS.
- **Visual Direction:** Precision Civil Engineering & Asphalt Telemetry — high-integrity navy/slate analytical surfaces paired with high-visibility amber safety accents, crisp 1px structural hairlines, tabular numeric alignment, and zero decorative clutter.
- **Design Dials:**
  - **Variance:** `6/10` — Balanced / Modern asymmetric analytical grids
  - **Motion:** `2/10` — Subtle, restrained micro-interactions (`useReducedMotion` compliant)
  - **Density:** `8/10` — Dense / Operational Dashboard

---

## 2. Layout Pattern & Section Structure

- **Application Pattern:** Authenticated SaaS App Shell (`Data-Dense Dashboard`) with fixed left sidebar (`256px` desktop, collapsible to `64px` or drawer on `< 1024px`), sticky `64px` topbar, fluid `12-column` analytical workspace (`max-w-[1440px]`), and clear section header + action bar.
- **Public / Entry Gateways (`/sign-in`, `/sign-up`, `/`):** Direct workspace entry or Clerk authentication gateway without marketing bloat or auto-playing carousels.
- **Page Composition Rules:**
  - Top row: Page title (`Fira Code`), operational subtitle, status/demo badge if applicable, and primary action button.
  - Analytical tier: Asymmetric grid (e.g. `4-col` KPI strip + `8/4` or `7/5` chart + live status split) rather than repetitive 3-column generic card grids.
  - Data tier: Dense filter toolbar + sortable/filterable data table or interactive studio (Estimator, Map, AI Chat).

---

## 3. Style & Mode Support

- **Primary Style:** Data-Dense Dashboard (`minimal padding, grid layout, space-efficient, maximum data visibility`).
- **Mode Support:** Light Mode (default operational theme for bright field/office daylight use) and Dark Mode (`class="dark"` via Tailwind CSS tokens). Both modes are first-class and independently verified for WCAG AA contrast.

---

## 4. Semantic Color Palette (Light Mode)

*Generated from UI/UX Pro Max (`Blue data + amber highlights`) with documented WCAG AA contrast adjustments:*

| Role | Hex | CSS Variable | Contrast / Usage Note |
|---|---|---|---|
| Background | `#F8FAFC` | `--color-background` | Page canvas (Slate 50) |
| Foreground | `#0F172A` | `--color-foreground` | **Accessibility Override:** Adjusted from `#1E3A8A` to `#0F172A` (Slate 900) for primary body text readability (`17.8:1` on `#F8FAFC`); `#1E3A8A` retained for brand/heading accents (`9.4:1`). |
| Card Surface | `#FFFFFF` | `--color-card` | Elevated card/panel surface |
| Card Foreground | `#0F172A` | `--color-card-foreground` | Primary card text (`18.1:1` on `#FFFFFF`) |
| Primary | `#1E40AF` | `--color-primary` | Primary interactive brand blue (`8.7:1` with `#FFFFFF`) |
| On Primary | `#FFFFFF` | `--color-on-primary` | White text/icons on Primary |
| Secondary | `#2563EB` | `--color-secondary` | **Accessibility Override:** Adjusted from `#3B82F6` (`3.68:1` with white) to `#2563EB` (`5.17:1` with `#FFFFFF`) or `#EFF6FF` soft tint (`#1E40AF` text) to guarantee >= 4.5:1 text contrast. |
| On Secondary | `#FFFFFF` | `--color-on-secondary` | White text on `#2563EB` (`5.17:1`) |
| Accent / Safety CTA | `#D97706` | `--color-accent` | Road-work amber highlight (`#0F172A` foreground = `6.3:1` contrast; **never** pair white text `#FFFFFF` on `#D97706`, which is only `3.19:1`). |
| On Accent | `#0F172A` | `--color-on-accent` | **Accessibility Override:** Enforced dark slate `#0F172A` (or `#000000`) on `#D97706` for >= 6.3:1 AA contrast. |
| Muted Surface | `#E9EEF6` | `--color-muted` | Subtle table header, zebra hover, secondary wells |
| Muted Foreground | `#475569` | `--color-muted-foreground` | Secondary labels/metadata (`7.3:1` on `#FFFFFF`, `7.0:1` on `#F8FAFC`) |
| Border | `#CBD5E1` | `--color-border` | **Accessibility Override:** Strengthened from `#DBEAFE` (`1.2:1`) to `#CBD5E1` (Slate 300, `1.5:1` subtle divider) with `#94A3B8` for interactive input borders (`>= 3:1` UI boundary contrast on `#FFFFFF`). |
| Input Border | `#94A3B8` | `--color-input` | >= 3:1 non-text UI boundary contrast on `#FFFFFF` |
| Ring (Focus) | `#1E40AF` | `--color-ring` | Visible `2px` focus ring (`8.7:1` against `#F8FAFC`) |
| Destructive | `#DC2626` | `--color-destructive` | Critical/Error (`4.83:1` with `#FFFFFF`) |
| On Destructive | `#FFFFFF` | `--color-on-destructive` | White text on `#DC2626` |

---

## 5. Dark Mode Token Mapping

Dark mode is explicitly calibrated for >= 4.5:1 body text and >= 3:1 UI borders (not inverted naively from light mode):

| Role | Dark Hex | CSS Variable | Contrast Note |
|---|---|---|---|
| Background | `#0B1120` | `--color-background` | Deep asphalt navy |
| Foreground | `#F1F5F9` | `--color-foreground` | Crisp light slate (`15.6:1` on `#0B1120`) |
| Card Surface | `#111827` | `--color-card` | Elevated dark panel (`#1E293B` for nested sub-cards) |
| Card Foreground | `#F8FAFC` | `--color-card-foreground` | `17.1:1` on `#111827` |
| Primary | `#3B82F6` | `--color-primary` | Bright operational blue (`4.6:1` on `#0B1120`; `#0B1120` text = `6.1:1`) |
| On Primary | `#0B1120` | `--color-on-primary` | Dark ink on `#3B82F6` (`6.1:1`) |
| Secondary | `#1E293B` | `--color-secondary` | Slate 800 button/surface (`#F1F5F9` text = `12.6:1`) |
| On Secondary | `#F1F5F9` | `--color-on-secondary` | High-contrast slate |
| Accent / Safety CTA | `#F59E0B` | `--color-accent` | Amber 500 (`#0B1120` ink = `9.6:1`) |
| On Accent | `#0B1120` | `--color-on-accent` | Deep navy ink |
| Muted Surface | `#1E293B` | `--color-muted` | Dark well / table header |
| Muted Foreground | `#94A3B8` | `--color-muted-foreground` | `6.4:1` on `#111827` |
| Border | `#334155` | `--color-border` | Crisp dark hairline (`2.2:1` subtle, `#475569` on inputs) |
| Input Border | `#475569` | `--color-input` | >= 3:1 UI boundary on `#111827` |
| Ring (Focus) | `#60A5FA` | `--color-ring` | High-visibility focus ring (`7.4:1` on `#0B1120`) |
| Destructive | `#EF4444` | `--color-destructive` | `#0B1120` text (`5.6:1`) or `#7F1D1D` surface with `#FECACA` text |
| On Destructive | `#0B1120` | `--color-on-destructive` | High-contrast ink |

---

## 6. Severity & Verification Status Semantics

Color is **never** the sole indicator—every status token pairs hue with an explicit text label and Lucide icon:

| Semantic State | Light Badge (Bg / Text / Border) | Dark Badge (Bg / Text / Border) | Lucide Icon |
|---|---|---|---|
| `critical` / `failed` | `#FEE2E2` / `#991B1B` / `#FCA5A5` | `#450A0A` / `#FECACA` / `#991B1B` | `AlertOctagon` |
| `high` / `uncalibrated` | `#FFEDD5` / `#9A3412` / `#FDBA74` | `#431407` / `#FED7AA` / `#9A3412` | `AlertTriangle` |
| `medium` / `estimated` / `demo` | `#FEF3C7` / `#92400E` / `#FCD34D` | `#451A03` / `#FDE68A` / `#92400E` | `Clock` / `Info` |
| `low` / `completed` / `physically_verified` | `#DCFCE7` / `#166534` / `#86EFAC` | `#052E16` / `#BBF7D0` / `#166534` | `CheckCircle2` |
| `processing` / `uploaded` / `ready` | `#DBEAFE` / `#1E40AF` / `#93C5FD` | `#172554` / `#BFDBFE` / `#1E40AF` | `Activity` / `UploadCloud` |
| `not_integrated` / `unconfigured` | `#F1F5F9` / `#334155` / `#CBD5E1` | `#1E293B` / `#CBD5E1` / `#475569` | `SlidersHorizontal` / `PauseCircle` |

---

## 7. Typography

- **Heading & Numeric Mono Font:** `Fira Code` (weights `400`, `500`, `600`, `700`) via `next/font/google` (`--font-heading`).
- **Body & UI Font:** `Fira Sans` (weights `300`, `400`, `500`, `600`, `700`) via `next/font/google` (`--font-body`).
- **Numeric Precision:** All KPI figures, coordinates, dimensions (`m`, `mm`, `m³`), masses (`kg`, `t`), currency amounts (`$`), confidence percentages, and timestamps MUST use `font-mono tabular-nums`.
- **Type Scale:**
  - Page H1: `1.5rem` (`24px`), `font-semibold`, `tracking-tight`, `leading-tight` (`Fira Code`)
  - Section H2: `1.125rem` (`18px`), `font-semibold`, `tracking-tight` (`Fira Code`)
  - Card Title H3: `0.9375rem` (`15px`), `font-semibold` (`Fira Code`)
  - Body Primary: `0.875rem` (`14px`), `leading-6` (`Fira Sans`)
  - Secondary / Table Cell: `0.8125rem` (`13px`), `leading-5` (`Fira Sans`)
  - Caption / Metadata: `0.75rem` (`12px`), `leading-4` (`Fira Sans` or `Fira Code`)

---

## 8. 4px-Grid Spacing & Density Scale

*Density Dial `8/10` — Operational Dashboard Grid:*

| Token | Value | Usage |
|---|---|---|
| `--space-xs` | `4px` (`0.25rem`) | Icon-to-label gap, tight chip padding |
| `--space-sm` | `8px` (`0.5rem`) | Control groups, dense cell horizontal/vertical rhythm |
| `--space-md` | `12px` (`0.75rem`) | Compact card padding, filter bar gaps |
| `--space-lg` | `16px` (`1rem`) | Standard panel padding, grid gutters (`gap-4`) |
| `--space-xl` | `20px` (`1.25rem`) | Primary dashboard card padding |
| `--space-2xl` | `24px` (`1.5rem`) | Page section spacing (`space-y-6`) |
| `--space-3xl` | `32px` (`2rem`) | Modal padding and major layout bands |

---

## 9. Nested Border Radii

Maintain concentric nested radii (`outer radius = inner radius + inner padding`):
- **Outer Shell / Modal:** `12px` (`rounded-xl`)
- **Cards / Panels / Data Tables:** `8px` (`rounded-lg`)
- **Inputs / Buttons / Nested Sub-panels:** `6px` (`rounded-md`)
- **Badges / Chips / Code Pills:** `4px` (`rounded`) or `9999px` (`rounded-full`) for status pills

---

## 10. Hairline Borders & Elevation Shadows

- **Primary Depth Strategy:** Crisp 1px hairline borders (`border border-border`) over heavy drop shadows.
- **Shadow Tokens:**
  - `--shadow-sm`: `0 1px 2px rgba(15, 23, 42, 0.05)` (cards, interactive buttons)
  - `--shadow-md`: `0 4px 6px -1px rgba(15, 23, 42, 0.08)` (dropdowns, popovers)
  - `--shadow-lg`: `0 10px 15px -3px rgba(15, 23, 42, 0.12)` (drawers, dialogs)
  - `--shadow-xl`: `0 20px 25px -5px rgba(15, 23, 42, 0.16)` (command/modal overlays)

---

## 11. Button Specs

- **Transitions:** Explicitly `transition-colors duration-150` (never `transition-all`, never `hover:scale-105`, never vertical layout shift).
- **Cursor & Hit Target:** `cursor-pointer` on enabled buttons; minimum height `36px` (`h-9`) on desktop dense toolbars, `44px` (`min-h-[44px]`) on primary mobile actions and icon-only touch controls.
- **Variants:**
  - `primary`: `bg-primary text-on-primary hover:bg-primary/90` (`#1E40AF` / `#FFFFFF` in light mode)
  - `accent`: `bg-accent text-on-accent hover:bg-accent/90 font-semibold` (`#D97706` / `#0F172A` in light mode — high-visibility safety CTA)
  - `secondary`: `bg-card border border-border text-foreground hover:bg-muted`
  - `outline`: `bg-transparent border border-input text-foreground hover:bg-muted`
  - `ghost`: `bg-transparent text-muted-foreground hover:text-foreground hover:bg-muted`
  - `destructive`: `bg-destructive text-on-destructive hover:bg-destructive/90`
- **Disabled:** `disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none`.

---

## 12. Card & KPI Stat Card Specs

- **Standard Card:** `bg-card text-card-foreground border border-border rounded-lg shadow-sm` (`p-4` or `p-5`). Interactive cards highlight border (`hover:border-primary/50`) without bouncing or shifting layout (`no translateY`, `no scale`).
- **KPI Stat Card:** Compact 3-tier vertical layout:
  1. Header row: uppercase-free concise metric label (`text-xs font-medium text-muted-foreground`) + right-aligned `16px` (`size-4`) Lucide icon inside a subtle muted container.
  2. Primary metric: `font-mono text-2xl font-bold tabular-nums tracking-tight text-foreground`.
  3. Footer line: source indicator (`Live DB` vs `Demo / Sample`) or deterministic unit/delta subtitle (`text-xs text-muted-foreground`).

---

## 13. Form Input & Validation Specs

- **Inputs / Selects / Textareas:** `h-9` (or `min-h-[44px]` on touch/mobile), `px-3 py-1.5`, `rounded-md`, `border border-input bg-card text-foreground text-sm`, `focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2`.
- **Labels & Help Text:** Explicit `<label htmlFor>` always visible above input (`text-xs font-medium text-foreground mb-1.5`); never use placeholder text as the sole label.
- **Validation Errors:** Inline error text (`text-xs text-destructive mt-1`) linked via `aria-describedby` and `aria-invalid="true"`; multi-field forms display an accessible error summary alert on failed submit.

---

## 14. Data Table & Row States

- **Container:** `overflow-x-auto rounded-lg border border-border bg-card` so wide analytical tables never trigger page-level horizontal scroll at `375px` or `768px`.
- **Header (`thead`):** `bg-muted/70 text-muted-foreground text-xs font-medium border-b border-border` with `px-3 py-2.5`.
- **Rows (`tbody tr`):** `border-b border-border/60 last:border-b-0 hover:bg-muted/40 transition-colors duration-150`.
- **Cells:** `px-3 py-2.5 text-[13px] align-middle`; numeric/ID/date columns apply `font-mono tabular-nums whitespace-nowrap`.
- **Row Selection / Click:** Rows opening a detail drawer must expose an explicit keyboard-focusable button/link rather than relying solely on `<tr onClick>`.

---

## 15. Modal, Drawer & Sheet Specs

- **Overlay Scrim:** `bg-slate-950/60 backdrop-blur-[2px]` providing clear foreground isolation.
- **Container:** `bg-card text-card-foreground border border-border rounded-xl shadow-xl`, max width `520px` for modals (`w-[calc(100vw-2rem)]`) and `480px–600px` for slide-over inspection detail drawers.
- **Keyboard & Focus:** Must trap focus inside open dialog, close on `Escape`, restore focus to trigger on close, and include an accessible `DialogTitle` + close button (`aria-label="Close"`).

---

## 16. Navigation Shell (Sidebar, Topbar, Breadcrumbs & Mobile Nav)

- **Desktop Sidebar (`lg:flex w-64`):** Fixed `256px` left rail (collapsible to `64px`), `bg-card border-r border-border`. Brand header with RoadSight AI logo mark (Lucide `ScanLine` / custom crisp SVG mark) + 10 organized workspace links grouped logically (`Operations`, `Engineering`, `Intelligence & System`).
- **Active Nav Item:** `bg-primary/10 text-primary border-l-2 border-primary font-medium` (in dark mode `bg-primary/15 text-blue-300`), crisp `size-4` Lucide icon.
- **Sticky Topbar (`h-16`):** `bg-card/95 backdrop-blur border-b border-border sticky top-0 z-30`. Contains:
  - Mobile drawer trigger (`lg:hidden`, `min-w-[44px] min-h-[44px]`)
  - Dynamic route breadcrumbs
  - Live System/AI health pill
  - Theme toggle (Light/Dark)
  - Notifications popover
  - Clerk `UserButton` or `"Preview Mode"` auth badge
- **Mobile Navigation (`< 1024px`):** Slide-over Sheet navigation drawer with full keyboard/screen-reader support and `44px` row tap targets.

---

## 17. Badge & Chip Specs

- **Structure:** Inline-flex `items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium border whitespace-nowrap`.
- **Rules:**
  - Always include text + optional `size-3.5` Lucide icon (`aria-hidden="true"`).
  - Never use pulsing dots or `"New ✨"` AI-slop badges.
  - Use explicit `"Demo / Sample Data"` amber/slate badge on views backed by sample fixtures.

---

## 18. Iconography

- **Library:** `lucide-react` ONLY across all components and navigation.
- **Zero Emojis:** Never render Unicode emojis (`🚧`, `🕳️`, `✨`, `🤖`, `📊`, etc.) as UI icons, badges, or headings.
- **Sizing & Stroke:** Standardize `size-4` (`16px`) inside buttons/nav/tables and `size-5` (`20px`) inside section headers/empty states, `strokeWidth={1.75}`.
- **Accessibility:** Decorative icons adjacent to text labels carry `aria-hidden="true"`; icon-only buttons carry explicit `aria-label`.

---

## 19. Recharts Visualization Rules

- **Chart Types:**
  - Trend over time (Monthly Inspections / Repair Volume): `AreaChart` or `LineChart` with `strokeWidth={2}`, `fillOpacity={0.18}`, distinct stroke dash patterns (`strokeDasharray`) in multi-series lines so color is never the sole differentiator.
  - Severity / Material Breakdown: Horizontal or vertical `BarChart` with `radius={[4, 4, 0, 0]}`.
- **Palette (Accessible Data Series):**
  - Series 1 (Primary): `#1E40AF` (dark mode `#60A5FA`)
  - Series 2 (Amber Accent): `#D97706` (dark mode `#F59E0B`)
  - Series 3 (Teal / Verified): `#0D9488` (dark mode `#2DD4BF`)
  - Series 4 (Critical): `#DC2626` (dark mode `#F87171`)
- **Typography & Tooltips:** Axes use `Fira Code` `11px` muted tick labels; tooltips use solid `bg-card border border-border rounded-md shadow-md text-xs font-mono tabular-nums`.
- **A11y Fallback:** Every chart container includes a descriptive `aria-label` or visible summary metric readout.

---

## 20. Leaflet Map Marker Styling

- **Implementation:** Vanilla `leaflet` (`L.map` in client-only `dynamic(..., { ssr: false })` wrapper) with `map.remove()` cleanup on unmount.
- **Custom SVG Markers (`L.divIcon`):** Crisp circular pin markers with white/dark outer ring and inner severity color (`critical: #DC2626`, `high: #EA580C`, `medium: #D97706`, `low: #16A34A`) + accessible popup showing Pothole/Inspection ID, GPS coordinates (`font-mono`), severity label, and verification status.
- **Controls:** Explicit keyboard-accessible severity and road filter bar above the map container; map canvas never traps page scroll unintentionally.

---

## 21. Motion & `useReducedMotion` Rules

- **Framer Motion Discipline:**
  - Always inspect `const shouldReduceMotion = useReducedMotion();`.
  - When `shouldReduceMotion` is `true`, set transition durations to `0` and omit positional offsets (`y: 0`).
  - Standard entrance: `initial={{ opacity: 0, y: 8 }}` -> `animate={{ opacity: 1, y: 0 }}`, `transition={{ duration: 0.2, ease: "easeOut" }}`.
- **CSS Reduced Motion:** Include `@media (prefers-reduced-motion: reduce)` rule in `globals.css` disabling animations/transitions globally.
- **Forbidden Motion:** No `hover:scale-105`, no infinite decorative bouncing/pulsing blobs, no GSAP ScrollTrigger hiding critical content at `opacity: 0`.

---

## 22. Loading, Empty, Error & Demo-Label Patterns

Every one of the 10 workspace sections must handle all four states explicitly:
1. **Loading:** Structural `Skeleton` placeholders matching the final layout dimensions (preventing CLS).
2. **Empty:** Bordered dashed/muted container with a `size-8` Lucide icon, concise explanation, and primary CTA (e.g., `"Upload First Inspection"`).
3. **Error:** Inline `Alert` banner (`border-destructive/40 bg-destructive/5`) displaying backend `error.code`, human-readable message, `request_id` if present, and a `"Retry"` button.
4. **Demo / Sample Data Label:** Explicit `"Demo / Sample Data"` banner explaining which data is illustrative pending future CV/GIS backend endpoints.

---

## 23. Accessibility (WCAG 2.1/2.2 AA)

- **Text Contrast:** >= `4.5:1` for normal text, >= `3:1` for large text (`>= 18px bold` or `>= 24px`) in both Light and Dark modes.
- **Non-Text Contrast:** >= `3:1` for input borders, focus rings, icons conveying state, and chart elements.
- **Keyboard Navigation:** All controls, tabs, table actions, drawers, and map filters operable via `Tab` / `Shift+Tab` / `Enter` / `Escape`; visible `focus-visible:ring-2 focus-visible:ring-ring` ring never obscured by sticky headers (`scroll-pt-20`).
- **Touch Targets:** Minimum `44px x 44px` hit target on mobile (`< 768px`) for nav triggers, buttons, and icon actions.
- **Skip Link:** Provide a visually hidden `"Skip to main content"` link at top of shell (`focus:not-sr-only`).

---

## 24. Responsive Breakpoints

Verify zero horizontal page overflow (`document.documentElement.scrollWidth <= window.innerWidth`) and clean layout adaptation across:
- **`375px` (Mobile):** Single-column stacked KPIs and forms, mobile drawer nav, horizontally scrollable `overflow-x-auto` table wrappers, `44px` touch targets.
- **`768px` (Tablet):** 2-column KPI grid, collapsible/drawer sidebar, comfortable side-by-side filters.
- **`1024px` (Small Desktop):** Persistent sidebar (`224px–256px`), 2-to-4 column KPI grid, asymmetric analytical panels.
- **`1440px` (Large Desktop):** Full `256px` sidebar + 4-column KPI strip + 12-column analytical workspace (`max-w-[1440px]`).

---

## 25. Unslop Anti-Patterns & Pre-Delivery Checklist

### Forbidden Anti-Patterns
- **NO** purple-to-indigo mesh gradients (`from-purple-600 to-indigo-600`), neon blurs, glowing blobs, or gradient hero text.
- **NO** plain Inter or Roboto for headings (`Fira Code` + `Fira Sans` only).
- **NO** formulaic "Hero + 3 identical 01/02/03 cards" marketing blocks inside the SaaS workspace.
- **NO** emojis as UI icons.
- **NO** `hover:scale-105` bouncy springs or `transition-all`.
- **NO** decorative non-functional buttons or fabricated AI/CV outputs presented as live detections.

### Pre-Delivery Checklist
- [ ] All icons are `lucide-react` SVGs with `aria-hidden="true"` on decorative icons and `aria-label` on icon-only controls
- [ ] `Fira Code` headings/tabular metrics + `Fira Sans` body loaded via `next/font/google`
- [ ] Light and Dark modes pass WCAG AA `4.5:1` text and `3:1` UI/focus contrast
- [ ] Visible keyboard focus rings (`focus-visible:ring-2`) unobscured by sticky topbar
- [ ] `useReducedMotion()` respected in all Framer Motion components
- [ ] Loading, Empty, Error, and `Demo / Sample Data` states implemented across all 10 routes
- [ ] Verified clean rendering and zero horizontal overflow at `375px`, `768px`, `1024px`, and `1440px`
