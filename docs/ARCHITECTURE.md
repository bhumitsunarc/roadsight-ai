# System Architecture (`docs/ARCHITECTURE.md`)

RoadSight AI follows a modular, decoupled client–server architecture designed for deterministic engineering calculations, safe media handling, and incremental integration of computer vision and RAG capabilities without fabricating unimplemented AI outputs.

---

## 1. High-Level Architecture

```text
+-------------------------------------------------------------------+
|                   Next.js 15 Frontend (App Router)                |
|  - React 19, TypeScript strict, Tailwind CSS v3.4, shadcn/ui      |
|  - Redux Toolkit (UI/Workspace state) + TanStack Query v5         |
|  - Axios client (/api/v1/*) + normalized ApiError envelope        |
|  - Hook-safe Clerk AuthWrapper (Clerk Mode <-> Preview Mode)      |
|  - Recharts (analytics), Client-only Leaflet (map), Framer Motion |
+---------------------------------+---------------------------------+
                                  | HTTPS / JSON / multipart-form-data
                                  | X-Request-ID propagation
                                  v
+-------------------------------------------------------------------+
|                   FastAPI Backend (Python 3.12)                   |
|  - API v1 Router (/api/v1/*) + RequestIDMiddleware + CORS         |
|  - Unified Error Envelope (4xx/5xx -> ErrorEnvelope JSON)         |
|  - Pydantic v2 validation + Synchronous SQLAlchemy 2.x Sessions   |
+--------+----------------+-----------------+-----------------------+
         |                |                 |
         v                v                 v
+----------------+ +--------------+ +-------------------------------+
| StorageBackend | | Relational   | | Modular Domain Services       |
| - LocalDisk    | | Database     | | - Deterministic Estimation    |
|   (./storage/  | | - SQLite dev | |   Engine (zero LLM)           |
|    uploads)    | | - PostgreSQL | | - GeminiService (google-genai)|
| - S3Storage    | |   (PostGIS & | | - 5 CV Interfaces (stubs)     |
|   (optional    | |    pgvector  | | - 3 LangGraph-ready Agents    |
|    boto3)      | |    ready)    | | - RAG Pipeline (architecture) |
+----------------+ +--------------+ +-------------------------------+
```

---

## 2. Frontend Architecture (`frontend/`)

### Core Stack & Styling
- **Framework:** Next.js 15 (`^15.2.3`) App Router with React 19 (`^19.0.0`) and TypeScript `"strict": true` (`frontend/tsconfig.json`).
- **Styling & Design System:** Tailwind CSS v3.4 (`tailwindcss@^3.4.17`, `tailwindcss-animate@^1.0.7`) wired to CSS custom properties in `src/app/globals.css` derived from `design-system/MASTER.md`.
  - **Typography:** `Fira Code` (`--font-heading`) for headings and `tabular-nums` telemetry metrics; `Fira Sans` (`--font-body`) for UI and body text, loaded via `next/font/google` in `src/app/layout.tsx`.
  - **Icons & Motion:** Lucide React SVG icons exclusively (`size-4` / `size-5`; zero emoji UI icons). Framer Motion wrapped in `<MotionConfig reducedMotion="user">` in `src/app/providers.tsx` and `useReducedMotion()` in interactive views.
  - **Visualizations:**
    - **Charts:** `recharts@^2.15.1` (with `"overrides": { "react-is": "^19.0.0" }` in `package.json` for clean React 19 resolution).
    - **Maps:** Vanilla `leaflet@^1.9.4` + `@types/leaflet@^1.9.14` mounted inside a client-only (`next/dynamic(..., { ssr: false })`) `useRef` + `useEffect` wrapper with explicit `map.remove()` cleanup on unmount and `L.divIcon` severity markers.

### State Management & API Layer
- **Redux Toolkit (`src/store/`):**
  - `uiSlice.ts`: Sidebar collapsed state, mobile drawer state, light/dark `theme` synced to `document.documentElement.classList`, and notification feed.
  - `workspaceSlice.ts`: Operator preferences (`unitSystem`: `"metric" | "imperial"`, `defaultCurrency`: `"USD"`, `selectedProjectId`, `activeInspectionId`, `defaultMaterialCode`).
- **TanStack Query v5 (`src/lib/api/endpoints.ts`):** Manages server state, caching, periodic health polling (`30s` on `/health`, `/health/database`, `/ai/status`), and cache invalidation on inspection creation or media upload.
- **Axios Client (`src/lib/api/client.ts`):** Points to `${NEXT_PUBLIC_API_BASE_URL}/api/v1` (default `http://localhost:8000/api/v1`). A response interceptor normalizes FastAPI `ErrorEnvelope` responses, network outages (`BACKEND_UNREACHABLE`), and HTTP failures into a typed `ApiError`.

### Hook-Safe Clerk Authentication (`src/lib/auth.ts`, `src/app/providers.tsx`, `src/middleware.ts`)
- `isClerkConfigured()` validates that `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` starts with `pk_test_` or `pk_live_`, is at least 16 characters, and contains no placeholder markers.
- `src/app/providers.tsx` mounts `<ClerkProvider>` and `<ClerkAuthBridge>` (which invokes `@clerk/nextjs` `useUser()`) **only** when `isClerkConfigured()` is `true`. Otherwise, it supplies `PREVIEW_AUTH_STATE` directly via `AppAuthContext.Provider`, ensuring Clerk hooks are never called outside `<ClerkProvider>`.
- `src/middleware.ts` checks both `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` (`sk_test_` / `sk_live_`). When configured, it enforces `auth.protect()` via `clerkMiddleware` on all non-public routes (public routes: `/`, `/sign-in(.*)`, `/sign-up(.*)`). When unconfigured, it executes `NextResponse.next()` pass-through so `next build` and local development work without Clerk secrets.

### Application Shell & 10 Workspace Sections
- **Shell (`src/components/layout/`):** Collapsible desktop `Sidebar` (`256px` expanded / `64px` collapsed), sticky `64px` `Topbar` with `MobileNav` drawer trigger, `Breadcrumbs`, `ThemeToggle`, `NotificationsPopover`, and `AuthBadge`.
- **Workspace Routes:** `/dashboard` (and `/`), `/inspections`, `/potholes`, `/measurements`, `/estimates`, `/reports`, `/road-map`, `/ai-assistant`, `/projects`, and `/settings`, plus `/sign-in` and `/sign-up`.

---

## 3. Backend Architecture (`backend/`)

### FastAPI Core (`app/main.py`, `app/core/`)
- **App Factory (`create_app`):** Configures FastAPI metadata, OpenAPI (`/api/v1/openapi.json`, `/docs`, `/redoc`), CORS (`CORS_ORIGINS`), `RequestIDMiddleware` (reads incoming `X-Request-ID` or generates a UUIDv4, injects it into structured logs via `ContextVar`, and echoes `X-Request-ID` on responses), and global exception handlers.
- **Lifespan (`lifespan`):** Configures structured JSON/text logging, ensures `LOCAL_STORAGE_PATH` exists when `STORAGE_BACKEND=local`, and invokes `init_db()` inside a non-fatal `try/except` so missing/unreachable databases never crash startup.
- **Unified Error Envelope (`app/core/exceptions.py`):** All `AppException` subclasses, `RequestValidationError` (`422`), `StarletteHTTPException`, and unhandled `Exception` (`500`) responses return:
  ```json
  {
    "error": {
      "code": "ERROR_CODE",
      "message": "Human-readable error summary",
      "details": {},
      "request_id": "uuid-string",
      "timestamp": "2026-12-07T12:33:04Z"
    }
  }
  ```

### Database Layer (`app/db/`, `app/models/`, `alembic/`)
- **Locked Synchronous Contract:** Uses synchronous SQLAlchemy 2.x (`create_engine`, `sessionmaker`, `Session`), `psycopg[binary]` for PostgreSQL (`postgresql+psycopg://...`), and built-in `sqlite3` (`sqlite:///...` with `PRAGMA foreign_keys=ON` listener) for SQLite dev/tests. FastAPI DB route handlers are synchronous `def` functions using `Depends(get_db_session)`.
- **Cross-Dialect Portability (`app/db/types.py`):**
  - `GUID`: PostgreSQL `UUID(as_uuid=True)` / SQLite `CHAR(36)`.
  - `JSONDict`: PostgreSQL `JSONB` / SQLite `JSON`.
  - `EmbeddingVector`: Portable `Text` JSON float-array fallback alongside conditional PostgreSQL `vector(768)` provisioned in Alembic.
- **Idempotent Startup Seeding (`app/db/init_db.py`):** On SQLite local dev, creates tables via `Base.metadata.create_all()` and idempotently seeds only reference catalog `materials` and `material_prices` presets. Never fabricates users, projects, roads, inspections, or potholes.

### Storage Layer (`app/storage/`)
- `StorageBackend` (`base.py`) defines an S3-compatible interface (`save_file`, `get_file`, `delete_file`, `exists`, `get_url`) and `validate_storage_key()` rejecting absolute paths, backslashes, null bytes, and `..` traversal.
- `LocalDiskStorageBackend` (`local.py`) writes atomically via temporary file + `os.fsync` + `os.replace`, computes SHA-256 checksums while streaming 1 MiB chunks, and enforces `Path.is_relative_to(root_path)`.
- `S3StorageBackend` (`s3.py`) supports AWS S3, MinIO, or Cloudflare R2 via optional `boto3` (`uv sync --extra s3`) and raises `StorageNotConfiguredError` (`503`) if credentials/bucket or `boto3` are absent.

---

## 4. Service Layer Boundaries (`app/services/`)

All domain services in `backend/app/services/` are **decoupled from SQLAlchemy ORM models**, operating purely on Pydantic DTOs and standard Python types. Persistence and `Session` orchestration happen exclusively in `app/api/v1/endpoints/` and `app/api/deps.py`.

1. **Estimation (`services/estimation/`):** Deterministic unit normalization, depth-grid integration, reference material resolution, and volume/mass/cost arithmetic. Zero LLM involvement.
2. **Gemini AI (`services/ai/`):** Reusable `google-genai` SDK wrapper (`GeminiService`) with thread-safe sliding-window `RateLimiter`.
3. **Computer Vision (`services/cv/`):** Five abstract service interfaces (`PotholeDetectionService`, `PotholeSegmentationService`, `DepthEstimationService`, `MeasurementService`, `MaterialEstimationService`) backed by honest `not_integrated` stubs and a deterministic bridge for explicit dimensions/depth grids.
4. **Logical Agents (`services/agents/`):** Three LangGraph-ready `BaseAgent` implementations (`RoadInspectionAgent`, `MeasurementEstimationAgent`, `ReportKnowledgeAgent`) sharing `AgentState` `TypedDict` and routed by `AgentOrchestrator`.
5. **RAG (`services/rag/`):** Extraction (`DocumentExtractor`), deterministic overlapping chunking (`TextChunker`), embedding interface (`GeminiEmbeddingProvider`), parameterized cosine-similarity SQL builder (`PgVectorRetriever`), and orchestration (`RAGPipeline`).

---

## 5. Key Data Flows

### Flow A: Media Upload (`POST /api/v1/inspections/upload`)
1. Client submits `multipart/form-data` with `file` and optional `inspection_id`, `title`, `road_name_snapshot`, `latitude`, `longitude`, `capture_source`.
2. `_validate_upload_metadata()` checks extension and MIME type match against `ALLOWED_MEDIA_MIME_TYPES` (`415` on mismatch/unsupported).
3. If `inspection_id` is provided, DB existence is verified first (`404` if missing).
4. FastAPI reads the file in 1 MiB chunks (`UPLOAD_STREAM_CHUNK_BYTES`), aborting immediately with `413 PAYLOAD_TOO_LARGE` if `total_bytes > MAX_UPLOAD_SIZE_MB * 1024 * 1024`, or `400 BAD_REQUEST` if 0 bytes.
5. `_has_valid_magic_bytes()` verifies JPEG/PNG/WEBP/MP4/MOV/WEBM file headers and rejects executables (`MZ`, `\x7fELF`, `#!`).
6. Generates UUID-based `storage_key` (`inspections/{inspection_id}/{uuid4}{canonical_ext}`), writes to `StorageBackend`, and computes SHA-256.
7. Creates or updates `Inspection` (`status="uploaded"`) and inserts `InspectionImage` metadata inside a DB transaction. If DB commit fails, deletes the newly stored file via `storage.delete_file()` to prevent orphans.
8. Returns `201 Created` with `cv_pipeline_status: "not_integrated"`.

### Flow B: Deterministic Material Estimation (`POST /api/v1/estimates/calculate`)
1. Client (or `EstimatesWorkspace` form) submits dimensions (or `pixel_depth_grid` matrix + `pixel_gsd_mm`), units, `material_code`, optional density/price/allowance overrides, `measurement_verification_status`, and `persist` flag.
2. Pydantic validates shape-specific required fields (`422 VALIDATION_ERROR` if invalid).
3. `MaterialEstimationEngine.calculate()` converts all lengths to meters, density to `kg/m³`, and price to `per_kg`, computes volume (`rectangular`, `elliptical`, or `pixel_depth_grid`), applies compound compaction and wastage allowances, computes `mass_kg`, `mass_tonnes`, and `estimated_cost`, and builds `breakdown`, `assumptions`, and `formula_summary`.
4. If `persist=True`, opens a synchronous DB session (`503 DATABASE_UNAVAILABLE` if unconfigured/unreachable, `404 NOT_FOUND` if `pothole_id` is supplied and missing) and inserts an `Estimate` row.

### Flow C: AI Assistant Chat (`POST /api/v1/chat`)
1. Client sends `message`, `agent_role` (`auto` or explicit), optional `inspection_id`, `use_rag`, and `conversation_history` (max 20 turns).
2. If `inspection_id` is provided, `_load_inspection_context()` performs a best-effort metadata lookup without failing if the DB is absent.
3. `AgentOrchestrator.run()` selects the target agent (explicit role, `use_rag -> ReportKnowledgeAgent`, or keyword matching) and executes it.
4. `GeminiService` verifies `GEMINI_API_KEY` (`503 AI_NOT_CONFIGURED` if missing/placeholder) and acquires a sliding-window rate-limit token (`429 AI_RATE_LIMITED` if exhausted).
5. If `use_rag=True`, `RAGPipeline.retrieve()` checks embeddings & `PgVectorRetriever` readiness; when unconfigured (e.g., SQLite or missing pgvector), it sets `rag_context_used: false`, `rag_status: "unconfigured"`, empty `citations`, and explicit warnings rather than fabricating sources.
