# RoadSight AI

> **See the Damage. Measure the Impact. Plan the Repair.**

RoadSight AI is an AI-assisted road inspection and repair intelligence SaaS platform designed for civil engineers, municipal public works teams, and pavement maintenance contractors. It unifies inspection media intake, pothole damage tracking, deterministic repair material and cost estimation, geospatial corridor visualization, and Gemini-powered engineering assistance behind clean, modular boundaries.

---

## Key Capabilities & Honest Foundation Status

- **Inspection Intake & Media Storage:** Create road inspections, upload road images (`.jpg`, `.jpeg`, `.png`, `.webp`) and videos (`.mp4`, `.mov`, `.webm`) with streaming size/MIME/magic-byte validation, SHA-256 checksums, and path-traversal-safe local disk storage behind an S3-compatible `StorageBackend` interface (binaries are never stored in PostgreSQL).
- **Deterministic Material Estimation Engine (Operational):** Pure Python calculation engine computing cavity volume (`rectangular`, `elliptical`, and `pixel_depth_grid` Riemann depth integration), unit conversions (`mm`/`cm`/`m`/`in`/`ft`, `kg/m³`/`g/cm³`/`t/m³`/`lb/ft³`, `per_kg`/`per_tonne`/`per_lb`), compound compaction & wastage allowances, mass, and cost—with **zero LLM arithmetic**, explicit `estimated` vs `physically_verified` separation, and transparent assumptions.
- **Gemini AI Service & 3 Logical Agents (Ready when `GEMINI_API_KEY` is set):** Built on the official `google-genai` SDK with sliding-window rate limiting, structured JSON output, multimodal image analysis, and 3 LangGraph-ready logical agents (`RoadInspectionAgent`, `MeasurementEstimationAgent`, `ReportKnowledgeAgent`). Returns an honest `503 AI_NOT_CONFIGURED` when `GEMINI_API_KEY` is absent.
- **Computer Vision & RAG Foundations (Honest Stubs / Architecture Ready):** Defines clean interfaces for 5 CV services (targeting Ultralytics YOLO, YOLO-seg/SAM, Depth Anything V2, OpenCV camera calibration) and a full RAG pipeline (`DocumentExtractor`, `TextChunker`, `GeminiEmbeddingProvider`, `PgVectorRetriever`). Model weights are **not** auto-downloaded and detections/citations are **never** fabricated.
- **Enterprise SaaS Frontend (Next.js 15 + React 19):** 10 workspace sections built from a UI/UX Pro Max design system (`design-system/MASTER.md`), featuring Clerk authentication with graceful Preview Mode fallback when Clerk keys are unconfigured, and clearly labeled `Demo / Sample Data` banners on views awaiting dedicated Phase 2+ backend endpoints.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 15 (`^15.2.3`, App Router), React 19, TypeScript (`strict: true`), Tailwind CSS v3.4 (`tailwindcss-animate`), shadcn/ui (Radix UI), Lucide React, Framer Motion (`useReducedMotion`), Redux Toolkit, TanStack Query v5, Axios, React Hook Form + Zod, Recharts, Leaflet (`1.9.4`, client-only), Sonner, Clerk (`@clerk/nextjs`) |
| **Backend** | Python 3.11+ (pinned to 3.12 in `uv` venv), FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2.x (synchronous), Alembic, `psycopg[binary]`, `python-multipart`, `google-genai`, HTTPX |
| **Database & Storage** | SQLite local dev default (`./storage/roadsight_dev.db`) + PostgreSQL 13-table schema with conditional PostGIS & `pgvector` support; `LocalDiskStorageBackend` (default) behind S3-compatible `StorageBackend` (`boto3` optional) |
| **Testing & Quality** | Backend: `pytest`, `ruff` · Frontend: `tsc --noEmit`, ESLint (`next lint`), Vitest + React Testing Library (`jsdom`) |

---

## Architecture Highlights

1. **Zero-Docker Local Development:** Runs natively with local Node.js/npm and Python 3.12 (`uv`) using an auto-initialized SQLite dev database (`./storage/roadsight_dev.db`) out of the box, while keeping full PostgreSQL + Alembic compatibility.
2. **Strict Estimation Separation:** Gemini never invents dimensions, densities, or repair costs. All numerical volume/mass/cost math executes deterministically in `backend/app/services/estimation/`.
3. **Graceful Unconfigured Fallbacks:** Missing `GEMINI_API_KEY`, missing Clerk credentials, or an unconfigured/unreachable PostgreSQL instance never crash app startup or `next build`.
4. **Metadata vs. Binary Separation:** `inspection_images` stores checksums and `storage_key` references only; raw images/videos live in `StorageBackend`.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for detailed component boundaries and data flows.

---

## Repository Layout

```text
roadsight-ai/
├── .gitignore
├── README.md
├── design-system/
│   ├── MASTER.md                    # 25-element UI/UX Pro Max design specification
│   └── pages/                       # Page-specific design overrides (8 files)
├── docs/
│   ├── ARCHITECTURE.md              # Full-stack system architecture & data flows
│   ├── API_DOCUMENTATION.md         # Contracts for all 10 /api/v1/* endpoints
│   ├── DATABASE_SCHEMA.md           # 13 SQLAlchemy tables, Alembic, PostGIS/pgvector
│   ├── AI_ARCHITECTURE.md           # Gemini, CV interfaces, 3 agents, RAG, Estimator
│   ├── DEVELOPMENT_GUIDE.md         # Local setup, env vars, testing, migrations
│   ├── ROADMAP.md                   # Phased delivery roadmap (Phases 1–5)
│   └── IMPLEMENTATION_STATUS.md     # Operational vs stub vs planned matrix & demo data
├── backend/
│   ├── .env.example
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/0001_initial_schema.py
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, CORS, RequestID, error handlers
│   │   ├── core/                    # Settings, constants, unified error envelope, logging
│   │   ├── db/                      # Sync SQLAlchemy engine/session, types, idempotent init
│   │   ├── models/                  # 13 ORM models
│   │   ├── schemas/                 # Pydantic v2 request/response contracts
│   │   ├── storage/                 # StorageBackend, LocalDiskStorageBackend, S3StorageBackend
│   │   ├── services/                # estimation/, ai/, cv/, agents/, rag/
│   │   └── api/                     # FastAPI deps & v1 endpoints
│   └── tests/                       # Pytest unit and API tests
└── frontend/
    ├── .env.example
    ├── package.json
    ├── tailwind.config.ts
    ├── vitest.config.ts
    └── src/
        ├── middleware.ts            # Conditional Clerk route protection / preview pass-through
        ├── app/                     # App Router pages & providers
        ├── components/              # ui/, layout/, shared/, features/
        ├── lib/                     # auth.ts, demo-data.ts, utils.ts, api/
        └── store/                   # Redux Toolkit store (uiSlice, workspaceSlice)
```

---

## Quick Start (Local — No Docker)

### Prerequisites

- **Node.js** 20+ (tested on v24.22.0) and **npm**
- **Python** 3.11+ and **`uv`** (`uv` manages a pinned Python 3.12 virtualenv in `backend/.venv` for clean prebuilt Windows/POSIX wheels)
- *(Optional)* **PostgreSQL** 15+ (with optional `postgis` and `vector` extensions) if switching away from the default local SQLite database

### 1. Environment Files

Copy the example templates (never commit `.env` or `.env.local` files):

**Windows (PowerShell):**
```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```

**macOS / Linux (POSIX):**
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

Default local settings work immediately without external API keys or PostgreSQL:
- Backend uses `DATABASE_URL=sqlite:///./storage/roadsight_dev.db` and `LOCAL_STORAGE_PATH=./storage/uploads`.
- Frontend connects to `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` and runs in **Preview Mode** if Clerk keys are blank.

### 2. Start the Backend (FastAPI)

**Windows (PowerShell):**
```powershell
cd d:\roadsight-ai\backend
uv venv --python 3.12
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**macOS / Linux (POSIX):**
```bash
cd backend
uv venv --python 3.12
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify backend health and API docs:
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### 3. Start the Frontend (Next.js 15)

**Windows (PowerShell) / POSIX:**
```powershell
cd d:\roadsight-ai\frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

### 4. Run Verification Checks

**Backend (`backend/`):**
```powershell
uv run ruff check app tests
uv run pytest -v
```

**Frontend (`frontend/`):**
```powershell
npx tsc --noEmit
npm run lint
npm test
npm run build
```

---

## Environment Configuration Summary

| File | Key Variables | Default / Fallback Behavior |
|---|---|---|
| `backend/.env` | `DATABASE_URL` | Defaults to `sqlite:///./storage/roadsight_dev.db`. Set a `postgresql+psycopg://...` DSN for PostgreSQL, or empty `""` to test unconfigured `503 DATABASE_UNAVAILABLE` handling. |
| `backend/.env` | `STORAGE_BACKEND`, `LOCAL_STORAGE_PATH`, `MAX_UPLOAD_SIZE_MB` | `local` disk storage under `./storage/uploads` with `50` MB max upload limit. Optional `s3` mode requires `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `uv sync --extra s3`. |
| `backend/.env` | `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL`, `GEMINI_RATE_LIMIT_RPM` | Blank by default (`gemini-2.5-flash`, `text-embedding-004`, `30` RPM). When blank, `/api/v1/ai/status` reports `unconfigured` and `/api/v1/chat` returns `503 AI_NOT_CONFIGURED`. |
| `frontend/.env.local` | `NEXT_PUBLIC_API_BASE_URL` | Defaults to `http://localhost:8000`. |
| `frontend/.env.local` | `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` | Blank by default. When blank or placeholder, `AuthWrapper` and `middleware.ts` enter **Preview Mode** so routes and `next build` succeed without Clerk secrets. |

---

## Security & AI Integrity Commitments

1. **Secrets Stay Server-Side:** `GEMINI_API_KEY`, `CLERK_SECRET_KEY`, `S3_SECRET_ACCESS_KEY`, and `DATABASE_URL` credentials are never exposed in client bundles or committed to git (`.gitignore` excludes `.env`, `.env.*`, `storage/`, `*.db`).
2. **Safe File Uploads:** Extension + MIME + magic-byte checks, 1 MiB chunked streaming cap (`413 PAYLOAD_TOO_LARGE`), UUID-generated `storage_key`s with path-traversal protection, and automatic storage rollback if DB commit fails.
3. **Zero Fabricated AI/CV Claims:** Unintegrated CV models explicitly report `not_integrated`, unconfigured RAG explicitly reports `unconfigured` with empty citations, and quantitative repair math is strictly deterministic Python.

---

## Documentation Index

- **[System Architecture](docs/ARCHITECTURE.md)** — Frontend, Backend, Storage, AI/CV/RAG boundaries, and data flows
- **[API Documentation](docs/API_DOCUMENTATION.md)** — Complete specification for all 10 `/api/v1/*` endpoints and error envelopes
- **[Database Schema](docs/DATABASE_SCHEMA.md)** — 13-table ER model, columns, constraints, Alembic migrations, PostGIS/pgvector readiness
- **[AI & Estimation Architecture](docs/AI_ARCHITECTURE.md)** — Gemini SDK, 5 CV interfaces, 3 LangGraph-ready agents, RAG pipeline, deterministic estimation math
- **[Development Guide](docs/DEVELOPMENT_GUIDE.md)** — Detailed Windows/POSIX setup, environment variables, testing, linting, and Alembic workflows
- **[Roadmap](docs/ROADMAP.md)** — Phased implementation plan from Foundation to Production
- **[Implementation Status](docs/IMPLEMENTATION_STATUS.md)** — Operational vs. stub vs. planned matrix and frontend demo-data disclosures
- **[Design System Master Spec](design-system/MASTER.md)** — UI/UX Pro Max design tokens, typography, color contrast, and component rules
