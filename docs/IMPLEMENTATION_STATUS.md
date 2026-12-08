# Implementation Status (`docs/IMPLEMENTATION_STATUS.md`)

This document tracks the exact implementation boundary of the RoadSight AI foundation, separating **Implemented & Operational**, **Implemented as Foundation / Stub (Not Yet Integrated)**, and **Planned**, along with explicit demo-data disclosures for every frontend section.

---

## 1. Capability Matrix

### A. Implemented & Operational

| Area | Component | Details & Verification |
|---|---|---|
| **Backend Core** | FastAPI App, Config, CORS, Logging, Error Envelope | `app/main.py`, `app/core/*`: `X-Request-ID` propagation, structured JSON/text logging, unified `ErrorEnvelope` across all 4xx/5xx handlers. |
| **API v1 (10 Endpoints)** | Health, System, Inspections, AI Status, Estimates, Chat | All 10 `/api/v1/*` endpoints implemented in `app/api/v1/endpoints/*` with Pydantic v2 schemas (`app/schemas/*`). |
| **Database Layer** | 13 SQLAlchemy 2.x Sync Models + Alembic `0001_initial_schema.py` | Cross-dialect `GUID` (`UUID`/`CHAR(36)`), `JSONDict` (`JSONB`/`JSON`), `EmbeddingVector`, check/unique constraints, and conditional PostgreSQL PostGIS/pgvector DDL. |
| **Local Dev DB & Catalog** | SQLite Auto-Init & Reference Material Seeding | `sqlite:///./storage/roadsight_dev.db` auto-initializes tables and idempotently seeds 5 repair material presets (`materials`, `material_prices`) on startup; graceful non-crashing probe when unconfigured/unreachable. |
| **Media Upload & Storage** | `StorageBackend` + `LocalDiskStorageBackend` | Streaming 1 MiB chunk upload (`MAX_UPLOAD_SIZE_MB=50`), extension/MIME/magic-byte validation, SHA-256 checksum, path-traversal protection, atomic writes, and DB-error file rollback. |
| **Deterministic Estimator** | `MaterialEstimationEngine` + `integrate_depth_grid` | Pure Python volume (`rectangular`, `elliptical`, `pixel_depth_grid`), unit conversion (`mm/cm/m/in/ft`, `kg/m3`, `g/cm3`, `t/m3`, `lb/ft3`, `per_kg/tonne/lb`), compound compaction/wastage allowances, cost math, and `estimated` vs `physically_verified` flags. |
| **Gemini LLM Client** | `GeminiService` + `RateLimiter` (`google-genai`) | Supports text generation, Pydantic structured JSON, multimodal `image/*` analysis, and thread-safe sliding-window RPM limiting. Operates when `GEMINI_API_KEY` is provided; returns `503 AI_NOT_CONFIGURED` otherwise. |
| **Frontend Shell & Design** | Next.js 15, React 19, Tailwind v3.4, Design System | `design-system/MASTER.md` + 8 page overrides; collapsible sidebar, sticky topbar, breadcrumbs, theme toggle, notifications popover, hook-safe Clerk `AuthWrapper` (with Preview Mode fallback), Axios error normalizer, Redux Toolkit, TanStack Query v5. |
| **Tests & Tooling** | Pytest, Ruff, Vitest, ESLint, `tsc --noEmit` | Comprehensive backend unit/API tests (`backend/tests/test_*.py`), frontend `vitest` suite, and strict TypeScript/linting configuration. |

---

### B. Implemented as Foundation / Stub (Not Yet Integrated)

| Area | Component | Current Honest State |
|---|---|---|
| **Computer Vision (5 Services)** | `StubPotholeDetectionService`, `StubPotholeSegmentationService`, `StubDepthEstimationService`, `StubMeasurementService`, `DeterministicMaterialEstimationService` | Interfaces and DTOs are complete; `GET /api/v1/ai/status` reports `status="not_integrated"`, `ready=false`, `cv_auto_measure_ready=false`. Direct CV calls raise `501 CVModelNotIntegratedError` (except `StubMeasurementService.measure` when explicit `depth_grid_m` + `pixel_gsd_mm` are passed, which runs deterministic integration marked `uncalibrated`/`estimated`). **No YOLO or Depth Anything V2 weights are auto-downloaded.** |
| **Logical Agents (3 Agents)** | `RoadInspectionAgent`, `MeasurementEstimationAgent`, `ReportKnowledgeAgent`, `AgentOrchestrator` | Pure Python + `AgentState` `TypedDict` + `.to_langgraph_node()` adapters are operational for single-turn/conversational routing; full compiled LangGraph `StateGraph` multi-step execution is prepared for Phase 4. |
| **RAG Pipeline** | `DocumentExtractor`, `TextChunker`, `GeminiEmbeddingProvider`, `PgVectorRetriever`, `RAGPipeline` | Extraction (`.txt/.md/.csv/.json` native; `.pdf/.docx/.xlsx` optional via `uv sync --extra rag`), deterministic chunking, embedding client, and parameterized pgvector SQL builder exist and are unit-tested. Not yet wired to live DB document upload endpoints or active pgvector index (`rag.status="architecture_ready"`, `retriever_configured=false`). |
| **S3 Object Storage** | `S3StorageBackend` | Interface and `boto3` client logic (`uv sync --extra s3`) implemented; raises explicit `503 StorageNotConfiguredError` until S3/MinIO/R2 credentials and `STORAGE_BACKEND=s3` are configured. |
| **Reports Export Foundation** | Client-side print/PDF & CSV download | `/reports` provides working client-side `.csv` download and print-ready report formatting; server-side PDF/XLSX generation and `reports` DB persistence are Phase 4. |

---

### C. Planned (Phase 2–5)

- Live Ultralytics YOLO detection, YOLO-seg/SAM polygon segmentation, and Depth Anything V2 monocular depth estimation workers
- Automated OpenCV camera/reference-target calibration pipeline
- Dedicated backend CRUD endpoints for `/api/v1/potholes`, `/api/v1/measurements`, `/api/v1/projects`, `/api/v1/roads`, `/api/v1/reports`, and `/api/v1/knowledge/documents`
- Live PostgreSQL + PostGIS spatial queries and active `pgvector` HNSW similarity retrieval
- Compiled LangGraph multi-agent supervisor workflow
- Backend Clerk JWT verification & webhook user synchronization

---

## 2. Frontend Section Wiring & Demo-Data Disclosures

Every workspace section implements explicit loading, empty, and error states. Sections awaiting dedicated Phase 2+ backend endpoints display a `DemoDataBanner` (`Demo / Sample Data`) so engineers never confuse sample fixtures with live database records. **Unslop visual polish applied:** subtle card elevation, branded focus-visible rings, responsive chart heights, and demo-data transparency badges.

| Route | Section | Live Backend Endpoints Wired | Demo / Sample Data Disclosure | Unslop Polish |
|---|---|---|---|---|
| `/` & `/dashboard` | **Dashboard** | `GET /api/v1/health`, `GET /api/v1/health/database`, `GET /api/v1/ai/status`, `GET /api/v1/inspections`, `POST /api/v1/inspections` | Live health, AI readiness, and inspections table; monthly Recharts trends (`DEMO_MONTHLY_TRENDS`) and pothole severity aggregates (`DEMO_SEVERITY_BREAKDOWN`) carry explicit `Demo / Sample Data` labeling. | Card elevation (`bg-white/90 backdrop-blur-sm`), responsive charts (`h-full min-h-[280px]`), branded focus-visible ring (`var(--focus-ring)`) |
| `/inspections` | **Inspections** | `GET /api/v1/inspections`, `POST /api/v1/inspections`, `GET /api/v1/inspections/{id}`, `POST /api/v1/inspections/upload` | **100% Live API** (real upload validation, Axios progress tracking, SHA-256 & storage key readout). | StatusBadge demo transparency (`bg-[#FEF3C7]/50` + `border border-primary`) |
| `/potholes` | **Potholes** | *(Phase 2 backend planned; global shell `Topbar.tsx` polls `GET /api/v1/ai/status`)* | Displays clearly labeled `Demo / Sample Data` (`DEMO_POTHOLES`) with `CV Detection: Not Integrated` notice and interactive SVG polygon overlay preview; `PotholesWorkspace` does not call `/api/v1/ai/status` directly. | Empty-state with CTA; CV stub notice badge |
| `/measurements` | **Measurements** | *(Phase 2 backend planned; global shell `Topbar.tsx` polls `GET /api/v1/ai/status`)* | Displays clearly labeled `Demo / Sample Data` (`DEMO_MEASUREMENTS`) illustrating `estimated` vs `physically_verified` and `calibrated` vs `uncalibrated` badges; `MeasurementsWorkspace` does not call `/api/v1/ai/status` directly. | Demo data transparency in badges |
| `/estimates` | **Material Estimation** | `POST /api/v1/estimates/calculate` | **100% Live Deterministic Backend Engine** (with client-side JSON/CSV quote export; presets match `app/core/constants.py`). | StatCard `isDemo` prop + warning text; StatusBadge demo styling |
| `/reports` | **Reports** | *(Phase 4 backend planned)* | Displays clearly labeled `Demo / Sample Data` (`DEMO_REPORTS`) with working client-side print/PDF view and `.csv` export download. | — |
| `/road-map` | **Road Map** | `GET /api/v1/inspections` (GPS-tagged live inspections merged when present) | Combines any live inspections having `latitude`/`longitude` with clearly labeled `Demo / Sample Data` (`DEMO_ROAD_MAP_POINTS`) on a client-only Leaflet map. | — |
| `/ai-assistant` | **AI Assistant** | `GET /api/v1/ai/status`, `GET /api/v1/inspections`, `POST /api/v1/chat` | **100% Live API**; surfaces inline `503 AI_NOT_CONFIGURED` guidance banner when `GEMINI_API_KEY` is unset and honest RAG status when `use_rag` is toggled. | Focus-visible ring consistency |
| `/projects` | **Projects & Roads** | *(Phase 3 backend planned)* | Displays clearly labeled `Demo / Sample Data` (`DEMO_PROJECTS`) corridor & road registry. | — |
| `/settings` | **Settings** | `GET /api/v1/system/info`, `GET /api/v1/health/database`, `GET /api/v1/ai/status` | Live backend, database, AI/CV, and Clerk credential status readouts, plus client-side Redux unit/currency preferences and material preset reference table. | — |
| `/sign-in`, `/sign-up` | **Clerk Auth** | Clerk hosted UI (when keys set) | Renders Clerk `<SignIn />` / `<SignUp />` when configured, or an explicit setup guide pointing to `frontend/.env.example` when running in Preview Mode. | — |
