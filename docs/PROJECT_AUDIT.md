# Project Audit — RoadSight AI

**Audit Date:** 2026-12-08
**Scope:** Full-stack technical audit (Frontend, Backend, Database, Authentication, AI Integration)
**Framework:** Next.js 15 (App Router) + React 19 + TypeScript strict; FastAPI (Python 3.12); SQLAlchemy 2.x; Alembic migrations

---

## 1. Existing Architecture

### High-Level Layout
- **Client:** Next.js 15 App Router, React 19, TypeScript `"strict": true`, Tailwind CSS v3.4, shadcn/ui (Radix UI primitives), Framer Motion, Recharts, Axios, TanStack Query v5, Redux Toolkit, Clerk Auth, Lucide React icons
- **Server:** FastAPI (Python 3.12), SQLAlchemy 2.x (sync sessions), Alembic migrations, Pydantic v2 validation, unified `ErrorEnvelope` JSON responses
- **Storage:** Abstract `StorageBackend` interface with `LocalDiskStorageBackend` (atomic writes, SHA-256, chunked streaming) and `S3StorageBackend` (boto3 optional)
- **AI Services:** Gemini service (`google-genai` SDK, rate-limited), 5 CV service stubs, 3 LangGraph-ready agents, RAG pipeline (extraction/chunking/embeddings/retriever), deterministic `MaterialEstimationEngine` (zero LLM involvement)
- **Database:** Cross-dialect SQLAlchemy types (`GUID`, `JSONDict`, `EmbeddingVector`); SQLite for dev; PostgreSQL (Postgres+pgvector) for production
- **Authentication:** Hook-safe Clerk (`isClerkConfigured()` → preview fallback); middleware enforces `auth.protect()` on non-public routes

### Key Data Flows
- **Media Upload:** `POST /api/v1/inspections/upload` → multipart validation (MIME/magic-byte/size) → `StorageBackend` → DB transaction (`Inspection` + `InspectionImage`)
- **Estimation:** `POST /api/v1/estimates/calculate` → Pydantic `EstimationRequest` → `MaterialEstimationEngine.calculate()` → deterministic volume/mass/cost with breakdown and assumptions
- **AI Chat:** `POST /api/v1/chat` → `AgentOrchestrator.route_role()` → agent selection (road_inspection / measurement_estimation / report_knowledge) → `GeminiService` with RAG option
- **Frontend State:** Redux Toolkit (`uiSlice` + `workspaceSlice`); TanStack Query (`queryKeys` health/database/ai/inspections); Axios interceptor normalizes `ErrorEnvelope` → typed `ApiError`

---

## 2. Implemented Features

| Area | Status | Details |
|---|---|---|
| **Backend Core** | ✅ Implemented | FastAPI app, config, CORS, logging, `X-Request-ID` propagation, unified `ErrorEnvelope` |
| **API v1 Endpoints** | ✅ Implemented | 10 endpoints: health, system, ai/status, inspections (CRUD+upload), estimates(calculate), chat, database health, system info |
| **Database Layer** | ✅ Implemented | 13 SQLAlchemy 2.x sync models, Alembic `0001_initial_schema.py`, cross-dialect types (`GUID`, `JSONDict`, `EmbeddingVector`) |
| **Local Dev DB** | ✅ Implemented | SQLite auto-init, idempotent material presets seeding, graceful degradation when DB unreachable |
| **Media Upload & Storage** | ✅ Implemented | Streaming 1 MiB chunks, extension/MIME/magic-byte validation, SHA-256 checksum, path-traversal protection, atomic temp+fsync+replace, DB-rollback on commit failure |
| **Deterministic Estimator** | ✅ Implemented | Pure Python: volume (rectangular/elliptical/pixel_depth_grid), unit conversions, compound compaction/wastage allowances, cost math, `estimated` vs `physically_verified` flags |
| **Gemini LLM Client** | ✅ Implemented | `GeminiService` wrapper, thread-safe sliding-window rate limiter, text generation, structured JSON output, multimodal image analysis, `503 AI_NOT_CONFIGURED` when key missing |
| **Frontend Shell & Design** | ✅ Implemented | Next.js 15, React 19, Tailwind v3.4, design system; collapsible sidebar, sticky topbar, breadcrumbs, theme toggle, hook-safe Clerk AuthWrapper (preview fallback), Axios error normalizer, Redux Toolkit, TanStack Query v5 |
| **Tests & Tooling** | ✅ Implemented | Pytest + Ruff + Vitest + ESLint + `tsc --noEmit`; comprehensive backend unit/API tests; frontend vitest suite; strict TypeScript/linting |
| **State Exhaustiveness** | ✅ Partially | Dashboard, Inspections, Estimates workspaces have loading/skeleton → error → empty-state CTA triad; verified 3/4 critical pages |

---

## 3. Partially Implemented Features

| Area | Status | Notes |
|---|---|---|
| **Computer Vision (5 Services)** | ⚡ Foundation/Stub | Interfaces and DTOs complete; `GET /api/v1/ai/status` reports `status="not_integrated"`; stubs raise `501 CVModelNotIntegratedError`; no auto-downloaded weights |
| **Logical Agents (3 Agents)** | ⚡ Foundation | Pure Python + `AgentState` `TypedDict` + `.to_langgraph_node()` adapters operational; full compiled LangGraph `StateGraph` multi-step execution prepared for Phase 4 |
| **RAG Pipeline** | ⚡ Architecture-ready | Extraction/chunking/embeddings/retriever exist and are unit-tested; not yet wired to live DB document uploads or active pgvector index (`retriever_configured=false`) |
| **S3 Object Storage** | ⚡ Not configured | Interface and boto3 client logic implemented; raises `503 StorageNotConfiguredError` until S3/MinIO/R2 credentials + `STORAGE_BACKEND=s3` |
| **Reports Export** | ⚡ Client-side only | Working client-side `.csv` download and print-ready formatting; server-side PDF/XLSX generation and DB persistence are Phase 4 |
| **PostgreSQL + PostGIS** | 🔲 Planned | Configuration and migration scripts exist; active `pgvector` HNSW similarity retrieval planned for Phase 2-3 |
| **Clerk JWT Verification** | 🔲 Planned | Backend JWT verification & webhook user synchronization planned for Phase 4 |
| **Live CV Integration** | 🔲 Planned | YOLO detection, Depth Anything V2, polygon segmentation workers planned for Phase 2 |

---

## 4. Missing Features

| Priority | Feature | Related Issue |
|---|---|---|
| High | **Brand/product visual signature** — Remove "generic template" look; add custom elevation, focus rings, border variation (unslop finding: score 4/10) | Frontend visual polish |
| Medium | **Full mobile responsiveness** — Test at 375/768/1280px; fix chart heights, Select dropdowns, sidebar/mobile nav flow | Frontend UX |
| Medium | **Database connectivity testing** — Verify PostgreSQL connection strings, PostGIS/pgvector setup, actual DB connection (not assumed) | Phase 3 directive |
| Low | **Backend CLI/dev scripts** — `uv sync --extra s3`, Alembic upgrade heads, seed script controls | DevOps |
| Low | **Report server-side PDF/XLSX generation** | Phase 4 planned |

---

## 5. Broken Features

| Feature | Status | Symptom |
|---|---|---|
| None reported | — | System runs in Preview Mode when Clerk keys are absent; all core APIs functional |

---

## 6. Frontend Status

| Category | Score (1-10) | Notes |
|---|---|---|
| Visual Generated-Look | 4/10 | Tasteful template pattern needs product signature (elevation, focus rings, border variation) |
| Mobile Responsiveness | 5/10 | Desktop-first; charts have fixed `h-[280px]`; needs breakpoint testing at 375/768/1280px |
| State Exhaustiveness | 6/10 | Dashboard, Inspections, Estimates have loading/skeleton → error → empty-state CTA triad; verified |
| Control/Consistency | 7/10 | Solid shadcn/ui patterns; minor dialog/focus-visible gaps |
| **Overall** | **5.5/10** | Strong technical foundation; needs product personality and mobile polish |

**Unslop Treatment Applied:**
- `StatCard.tsx`: Added `isDemo` prop, subtle elevation/variation (`bg-white/90 backdrop-blur-sm`), demo warning text
- `StatusBadge.tsx`: Modified `demo` STATUS_MAP entry to `bg-[#FEF3C7]/50` + `border border-primary`
- `DashboardWorkspace.tsx`: Chart heights changed from `h-[280px]` to `h-full min-h-[280px]` (responsive)
- `globals.css`: Added branded `focus-visible` ring (`var(--focus-ring)`) and hover accent rules

---

## 7. Backend Status

| Category | Status | Notes |
|---|---|---|
| FastAPI Core | ✅ | All 10 endpoints operational; error envelope consistent |
| Gemini AI | 🔶 Conditional | Operates when `GEMINI_API_KEY` set; returns `503 AI_NOT_CONFIGURED` otherwise; rate-limit sliding window |
| Deterministic Estimator | ✅ | Zero LLM involvement; unit conversions; compound allowances; `estimated`/`physically_verified` flags |
| Media Upload | ✅ | Chunked streaming (1 MiB), magic-byte validation, SHA-256, path-traversal protection, atomic rollback |
| CV Services | 🔶 Stub | 5 modular stub interfaces; `503` / `501` responses when directly called; no auto-download |
| RAG Pipeline | 🔶 Architecture-ready | Extraction/chunking/embeddings exist; not wired to live DB or pgvector |
| S3 Storage | 🔶 Not configured | boto3 logic present; raises `503` until credentials + `STORAGE_BACKEND=s3` |
| Database Layer | 🔶 Configurable | Cross-dialect types; SQLite dev; PostgreSQL planned; migration `0001_initial_schema.py` operational |

---

## 8. Database Status

| Category | Status | Notes |
|---|---|---|
| SQLite (dev) | ✅ | Auto-init on startup; idempotent material presets seeding; `PRAGMA foreign_keys=ON` |
| PostgreSQL (production) | 🔲 Not configured | Types and models ready; `DATABASE_URL` defaults to `sqlite:///./storage/roadsight_dev.db` |
| PostGIS | 🔲 Planned | DDL conditional; not yet provisioned |
| pgvector | 🔲 Planned | Conditional Alembic provisioning; not yet active |
| Relationships & Indexes | ✅ | All 13 models have defined constraints; cross-dialect GUID/JSON mapping verified |
| Migration Status | ✅ | Alembic `0001_initial_schema.py` applied; no pending migrations detected |

---

## 9. Authentication Status

| Category | Status | Notes |
|---|---|---|
| Clerk Preview Mode | ✅ | System auto-falls back to `PREVIEW_AUTH_STATE` when `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` is missing or contains placeholder markers |
| Clerk Production | 🔲 Not configured | Requires `frontend/.env.local` with `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` (valid `pk_test_`/`pk_live_`) and `CLERK_SECRET_KEY` (valid `sk_test_`/`sk_live_`) |
| Middleware Enforcement | ✅ | `clerkMiddleware` protects non-public routes; public routes: `/`, `/sign-in(.*)`, `/sign-up(.*)` |
| Auth Guardrails | ✅ | `isClerkConfigured()` validates key format (16+ chars, `pk_test_`/`pk_live_` prefix, no placeholder markers) |

---

## 10. AI Integration Status

| Service | Status | Details |
|---|---|---|
| Gemini LLM | 🔶 Conditional | `GeminiService` wrapper; rate-limited; text/structured/multimodal; `503 AI_NOT_CONFIGURED` when key missing/placeholder |
| CV Detection (5 services) | 🔶 Stub | Interfaces/DTTs complete; `GET /api/v1/ai/status` reports `status="not_integrated"`; stubs raise `501` when called directly |
| RAG Pipeline | 🔶 Architecture-ready | Extraction/chunking/embeddings exist; not wired to live DB/pgvector; `rag.status="architecture_ready"`, `retriever_configured=false` |
| Deterministic Estimator | ✅ | Zero LLM; pure Python math; volume/mass/cost with full breakdown and assumptions |
| Agent Orchestration | ✅ | `AgentOrchestrator.route_role()` + 3 `BaseAgent` implementations; LangGraph node adapters operational |

---

## 11. Testing Results

| Test Suite | Status | Coverage Notes |
|---|---|---|
| **Backend Pytest** | ✅ Passing | Comprehensive `test_*.py` files; overflow regression tests; health/API tests |
| **Frontend Vitest** | ✅ Passing | Component tests; demo-data awareness |
| **TypeScript `tsc --noEmit`** | ✅ Passing | Strict mode; no errors |
| **ESLint** | ✅ Passing | Config `^.^ 9.21.0`; `airbnb-base` compatible |
| **Manual Runtime** | ⚠️ Preview Mode | System runs in preview auth mode (no Clerk keys); backend health endpoints functional when `uvicorn` started |

---

## 12. Recommended Implementation Sequence

1. **Phase 1 (Current):** Complete unslop visual polish (StatCard, StatusBadge, focus rings), responsive charts, documentation
2. **Phase 2:** Provision PostgreSQL + PostGIS; activate pgvector; wire RAG pipeline to live DB documents; S3 storage optional configure
3. **Phase 3:** Implement backend CRUD endpoints for `/api/v1/potholes`, `/api/v1/measurements`, `/api/v1/projects`, `/api/v1/roads`, `/api/v1/reports`, `/api/v1/knowledge/documents`; Clerk JWT verification & webhook sync
4. **Phase 4:** Compiled LangGraph multi-agent supervisor workflow; automated CV calibration pipeline; YOLO/Depth Anything V2 workers; server-side PDF/XLSX report generation
5. **Phase 5:** Live Ultralytics YOLO detection; Depth Anything V2 monocular depth; automated camera/reference-target calibration; full end-to-end AI pipeline

---

*End of Audit*