# Delivery Roadmap (`docs/ROADMAP.md`)

RoadSight AI is architected for incremental, production-oriented delivery without breaking existing contracts or fabricating unimplemented capabilities.

---

## Phase 1: Initial Foundation (Current — Implemented)

- **Design System & Frontend Shell:** UI/UX Pro Max design tokens (`design-system/MASTER.md` + 8 page overrides), Next.js 15 App Router + React 19 + Tailwind CSS v3.4 + shadcn/ui + Redux Toolkit + TanStack Query v5 + hook-safe Clerk auth wrapper (with Preview Mode fallback) + 10 workspace sections.
- **FastAPI Backend & 10 v1 Endpoints:** `/health`, `/health/database`, `/system/info`, `/inspections` (`GET`, `POST`, `/{id}`, `/upload`), `/ai/status`, `/estimates/calculate`, and `/chat`, with `X-Request-ID` middleware and unified `ErrorEnvelope`.
- **Relational Schema & Storage:** 13 SQLAlchemy 2.x synchronous models, Alembic migration `0001_initial_schema.py` (with conditional PostGIS/pgvector hooks), SQLite dev default + idempotent material catalog seeding, and `LocalDiskStorageBackend` behind an S3-compatible `StorageBackend` interface.
- **Deterministic Material Estimation Engine:** Pure Python volume (`rectangular`, `elliptical`, `pixel_depth_grid`), unit conversion, compound compaction/wastage allowance, mass, and cost calculations with `estimated` vs. `physically_verified` separation.
- **AI/CV/RAG Foundations:** Reusable `google-genai` `GeminiService` with sliding-window rate limiter, 5 honest `not_integrated` CV service interfaces, 3 LangGraph-ready logical agents + `AgentOrchestrator`, and DB-decoupled RAG extraction/chunking/embedding/retrieval components.

---

## Phase 2: Computer Vision & Metric Calibration Integration

- **Pothole Detection & Segmentation:**
  - Integrate Ultralytics YOLO weights behind `PotholeDetectionService` and YOLO-seg / SAM + OpenCV polygon extraction behind `PotholeSegmentationService`.
  - Add background job / async worker execution triggered after `POST /api/v1/inspections/upload` (transitioning inspections `uploaded -> processing -> completed | failed`).
  - Persist real `Pothole` bounding boxes, `segmentation_polygon_json`, and confidence scores to PostgreSQL, replacing demo fixtures on `/potholes`.
- **Monocular Depth & Camera Calibration:**
  - Integrate Depth Anything V2 behind `DepthEstimationService`.
  - Implement OpenCV camera intrinsics / reference-marker / lane-width scale calibration behind `MeasurementService`, piping calibrated `depth_grid_m` + `mask_grid` + `pixel_gsd_mm` directly into `integrate_depth_grid()` and `MaterialEstimationEngine`.
  - Expose dedicated `GET/POST /api/v1/potholes` and `GET/POST /api/v1/measurements` endpoints with explicit `calibration_status` and `verification_status` updates.

---

## Phase 3: PostgreSQL, PostGIS & pgvector Activation

- **Managed PostgreSQL Deployment:** Run `alembic upgrade head` against PostgreSQL 15+ with `postgis` and `vector` extensions enabled.
- **Geospatial Queries & Map API:**
  - Populate PostGIS `geom` (`Point`, SRID 4326) and `route_geom` (`LineString`, SRID 4326) columns from inspection/road coordinates.
  - Add `GET /api/v1/projects`, `GET /api/v1/roads`, and spatial bounding-box/corridor filtering endpoints for `/road-map` and `/projects`.
- **End-to-End RAG Ingestion & Retrieval:**
  - Add `/api/v1/knowledge/documents` upload/ingestion endpoints using `DocumentExtractor` (with `uv sync --extra rag`), `TextChunker`, and `GeminiEmbeddingProvider` (`text-embedding-004`, 768 dims).
  - Persist `KnowledgeDocument` and `DocumentChunk` rows (populating `embedding_vector vector(768)`) and wire live `Session`-backed `PgVectorRetriever` execution into `ReportKnowledgeAgent` and `/api/v1/chat`.

---

## Phase 4: LangGraph Multi-Agent Orchestration & Reporting Exports

- **LangGraph `StateGraph` Compilation:**
  - Compile `RoadInspectionAgent.to_langgraph_node()`, `MeasurementEstimationAgent.to_langgraph_node()`, and `ReportKnowledgeAgent.to_langgraph_node()` into a stateful LangGraph supervisor graph with conditional handoffs, tool-call guardrails, and checkpointing.
- **Persistent Reports & Server-Side Exports:**
  - Add `GET/POST /api/v1/reports` backed by the `reports` table (`Report` ORM model).
  - Generate server-side PDF and `.xlsx` workbooks stored in `StorageBackend` (`export_storage_key`), complementing the Phase 1 client-side print/CSV foundation.

---

## Phase 5: Object Storage & Production Hardening

- **S3 / MinIO / Cloudflare R2 Storage:** Enable `STORAGE_BACKEND=s3` (`uv sync --extra s3`) with presigned download URLs in `S3StorageBackend.get_url()`.
- **Clerk RBAC & Webhook Sync:** Add Clerk JWT verification middleware on FastAPI endpoints and Clerk webhook sync into the `users` table (`clerk_user_id`, roles: `admin`, `engineer`, `viewer`).
- **Observability & Scale:** Add OpenTelemetry tracing, structured audit logging for `physically_verified` sign-offs, rate-limit persistence (Redis), and CI/CD automated E2E verification across PostgreSQL + PostGIS + pgvector.
