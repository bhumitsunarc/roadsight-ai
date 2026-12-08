# API Documentation (`docs/API_DOCUMENTATION.md`)

All backend endpoints are mounted under the `/api/v1` prefix (configurable via `API_V1_PREFIX`). Interactive OpenAPI documentation is automatically served by FastAPI:
- **OpenAPI JSON:** `/api/v1/openapi.json`
- **Swagger UI:** `/docs`
- **ReDoc:** `/redoc`

---

## Global Conventions

### Request Tracing (`X-Request-ID`)
- Every request passes through `RequestIDMiddleware` (`app/core/logging.py`).
- If the caller provides an `X-Request-ID` header, it is preserved; otherwise a UUIDv4 is generated.
- The resolved ID is returned on the `X-Request-ID` response header and included in all structured logs and error payloads.

### Unified Error Envelope (`ErrorEnvelope`)
All `4xx` and `5xx` responses—including `AppException`, FastAPI `RequestValidationError` (`422`), `StarletteHTTPException`, and unhandled `500` exceptions—return:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": {},
    "request_id": "550e8400-e29b-41d4-a716-446655440000",
    "timestamp": "2026-12-07T12:33:04Z"
  }
}
```

#### Canonical Error Codes (`app/core/exceptions.py`)

| `error.code` | HTTP Status | Trigger |
|---|---|---|
| `BAD_REQUEST` | `400` | Empty upload (`0` bytes) or invalid request operation (also `501` when stub CV methods are invoked directly) |
| `NOT_FOUND` | `404` | Missing `inspection_id`, `project_id`, `road_id`, or `pothole_id` |
| `PAYLOAD_TOO_LARGE` | `413` | Uploaded file exceeds `MAX_UPLOAD_SIZE_MB` (default `50` MB) |
| `UNSUPPORTED_MEDIA_TYPE` | `415` | Disallowed extension, MIME mismatch, or invalid file magic bytes |
| `VALIDATION_ERROR` | `422` | Pydantic schema validation failure, unknown material without density, or invalid dimensions/units |
| `AI_RATE_LIMITED` | `429` | Gemini sliding-window RPM limit exceeded (`GEMINI_RATE_LIMIT_RPM`) |
| `INTERNAL_SERVER_ERROR` | `500` / `503` | Unexpected unhandled exception (`500`) or unconfigured `S3StorageBackend` (`503`) |
| `AI_SERVICE_ERROR` | `502` | Upstream Gemini API or structured output parsing failure |
| `DATABASE_UNAVAILABLE` | `503` | `DATABASE_URL` is empty or configured database is unreachable |
| `AI_NOT_CONFIGURED` | `503` | `GEMINI_API_KEY` is missing or a placeholder value |

---

## Endpoints Overview (10 Endpoints)

| # | Method | Path | Purpose | Status Codes |
|---|---|---|---|---|
| 1 | `GET` | `/api/v1/health` | Liveness probe (DB/AI independent) | `200` |
| 2 | `GET` | `/api/v1/health/database` | Non-crashing DB connectivity & extension probe | `200` |
| 3 | `GET` | `/api/v1/system/info` | Platform limits, storage, DB dialect, AI/CV flags | `200` |
| 4 | `GET` | `/api/v1/inspections` | Paginated, filterable inspection list | `200`, `422`, `503` |
| 5 | `POST` | `/api/v1/inspections` | Create an inspection metadata record | `201`, `404`, `422`, `503` |
| 6 | `GET` | `/api/v1/inspections/{inspection_id}` | Full inspection details + images + potholes | `200`, `404`, `422`, `503` |
| 7 | `POST` | `/api/v1/inspections/upload` | Multipart image/video upload to `StorageBackend` | `201`, `400`, `404`, `413`, `415`, `422`, `503` |
| 8 | `GET` | `/api/v1/ai/status` | Gemini, 5 CV stubs, 3 agents, and RAG status | `200` |
| 9 | `POST` | `/api/v1/estimates/calculate` | Deterministic material quantity & cost calculator | `200`, `404`, `422`, `503` |
| 10 | `POST` | `/api/v1/chat` | Logical agent chat routed to Gemini & optional RAG | `200`, `422`, `429`, `502`, `503` |

---

## Endpoint Specifications

### 1. `GET /api/v1/health`
Liveness health check. Never fails when database or AI keys are unconfigured.

- **Response (`200 OK`, `HealthResponse`):**
```json
{
  "status": "healthy",
  "service": "roadsight-ai-backend",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-12-07T12:33:04Z"
}
```

---

### 2. `GET /api/v1/health/database`
Probes database configuration, connectivity (`SELECT 1`), latency, and PostgreSQL extension availability (`postgis`, `vector`) without throwing unhandled 500s.

- **Response (`200 OK`, `DatabaseHealthResponse`):**
  - `status`: `"healthy" | "unconfigured" | "unreachable"`
  - `configured`: `boolean`
  - `reachable`: `boolean`
  - `dialect`: `"sqlite" | "postgresql" | "none" | string`
  - `latency_ms`: `number | null`
  - `extensions`: `{ "postgis": boolean | null, "pgvector": boolean | null }` (`null` for non-PostgreSQL or unreachable DB)
  - `message`: `string`

```json
{
  "status": "healthy",
  "configured": true,
  "reachable": true,
  "dialect": "sqlite",
  "latency_ms": 1.42,
  "extensions": {
    "postgis": null,
    "pgvector": null
  },
  "message": "Database connection is healthy."
}
```

---

### 3. `GET /api/v1/system/info`
Returns runtime version, active storage backend & upload constraints, database summary, and feature flags.

- **Response (`200 OK`, `SystemInfoResponse`):**
```json
{
  "app_name": "RoadSight AI",
  "version": "0.1.0",
  "environment": "development",
  "python_version": "3.12.x",
  "storage": {
    "backend": "local",
    "max_upload_mb": 50,
    "allowed_image_types": ["image/jpeg", "image/png", "image/webp"],
    "allowed_video_types": ["video/mp4", "video/quicktime", "video/webm"]
  },
  "database": {
    "configured": true,
    "dialect": "sqlite"
  },
  "features": {
    "cv_detection": "stub",
    "cv_segmentation": "stub",
    "depth_estimation": "stub",
    "gemini_llm": "unconfigured",
    "rag_pipeline": "architecture_ready",
    "deterministic_estimator": "operational"
  }
}
```

---

### 4. `GET /api/v1/inspections`
Lists road inspections ordered by `created_at DESC` with pagination and filters.

- **Query Parameters:**
  - `page`: `integer` (default `1`, `>= 1`)
  - `page_size`: `integer` (default `20`, `1..100`)
  - `status`: `"pending" | "uploaded" | "processing" | "completed" | "failed"` (optional)
  - `road_id`: `UUID` (optional)
  - `project_id`: `UUID` (optional)
  - `search`: `string` (optional, `max_length=200`; case-insensitive substring match against `title` or `road_name_snapshot`)

- **Response (`200 OK`, `InspectionListResponse`):**
```json
{
  "items": [
    {
      "id": "b2f3f3c4-7c9f-4d91-8a9a-1f45d2a7e001",
      "title": "I-90 Express Corridor Survey",
      "road_id": null,
      "project_id": null,
      "road_name_snapshot": "I-90 Westbound Mile 14.2",
      "inspector_name": "A. Rivera",
      "status": "uploaded",
      "capture_source": "dashcam",
      "captured_at": "2026-12-07T10:15:00Z",
      "latitude": 41.8818,
      "longitude": -87.6231,
      "image_count": 1,
      "pothole_count": 0,
      "created_at": "2026-12-07T10:16:00Z",
      "updated_at": "2026-12-07T10:16:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```
- **Error Responses:** `422 VALIDATION_ERROR`, `503 DATABASE_UNAVAILABLE`

---

### 5. `POST /api/v1/inspections`
Creates a new inspection metadata record (`status="pending"`).

- **Request Body (`InspectionCreateRequest`):**
  - `title`: `string` (**required**, 3–200 non-whitespace chars)
  - `description`: `string | null` (`max_length=2000`)
  - `project_id`: `UUID | null` (verified against `projects.id`; returns `404` if missing)
  - `road_id`: `UUID | null` (verified against `roads.id`; returns `404` if missing)
  - `road_name_snapshot`: `string | null` (`max_length=200`)
  - `inspector_name`: `string | null` (`max_length=120`)
  - `capture_source`: `"dashcam" | "drone" | "mobile" | "manual_upload"` (default `"manual_upload"`)
  - `latitude`: `number | null` (`-90.0 <= latitude <= 90.0`)
  - `longitude`: `number | null` (`-180.0 <= longitude <= 180.0`)
  - `captured_at`: `datetime | null` (ISO-8601)
  - `weather_conditions`: `string | null` (`max_length=100`)
  - `metadata_json`: `object` (default `{}`)

- **Response (`201 Created`, `InspectionDetailResponse`):** Full inspection object with `images: []`, `potholes: []`, `pothole_count: 0`, `estimate_count: 0`.
- **Error Responses:** `404 NOT_FOUND` (if `project_id` or `road_id` does not exist), `422 VALIDATION_ERROR`, `503 DATABASE_UNAVAILABLE`

---

### 6. `GET /api/v1/inspections/{inspection_id}`
Retrieves full inspection details, attached `InspectionImage` metadata, nested `PotholeSummary` records, and `estimate_count`.

- **Path Parameter:** `inspection_id: UUID`
- **Response (`200 OK`, `InspectionDetailResponse`):**
  Includes `images` array where each item has `id`, `inspection_id`, `media_type`, `original_filename`, `mime_type`, `file_size_bytes`, `sha256_checksum`, `storage_backend`, `storage_key`, `download_url_hint` (e.g., `/local-storage/...`), `width_px`, `height_px`, `duration_seconds`, `latitude`, `longitude`, `captured_at`, `calibration_status`, and `created_at`.
- **Error Responses:** `404 NOT_FOUND`, `422 VALIDATION_ERROR`, `503 DATABASE_UNAVAILABLE`

---

### 7. `POST /api/v1/inspections/upload`
Uploads a road inspection image or video to `StorageBackend` and records metadata in `inspection_images` (and creates an `Inspection` if `inspection_id` is omitted).

- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `file`: `UploadFile` (**required**)
  - `inspection_id`: `UUID | null` (optional; if provided and not found -> `404 NOT_FOUND`; if `pending`, transitions status to `"uploaded"`)
  - `title`: `string | null` (optional; used when creating a new inspection, otherwise derived from filename)
  - `road_name_snapshot`: `string | null` (optional)
  - `latitude`: `number | null` (`-90.0..90.0`)
  - `longitude`: `number | null` (`-180.0..180.0`)
  - `capture_source`: `"dashcam" | "drone" | "mobile" | "manual_upload"` (default `"manual_upload"`)

- **Validation Rules:**
  - **Images:** `.jpg`/`.jpeg` (`image/jpeg`), `.png` (`image/png`), `.webp` (`image/webp`)
  - **Videos:** `.mp4` (`video/mp4`), `.mov` (`video/quicktime`), `.webm` (`video/webm`)
  - Extension and MIME type must match (`415 UNSUPPORTED_MEDIA_TYPE`).
  - File header magic bytes must match format and must not start with executable headers `MZ`, `\x7fELF`, or `#!` (`415 UNSUPPORTED_MEDIA_TYPE`).
  - Empty `0`-byte files -> `400 BAD_REQUEST`.
  - Streamed in 1 MiB chunks up to `MAX_UPLOAD_SIZE_MB` (default `50` MB) -> `413 PAYLOAD_TOO_LARGE`.
  - DB transaction failure triggers automatic `storage.delete_file(storage_key)` cleanup.

- **Response (`201 Created`, `InspectionUploadResponse`):**
```json
{
  "inspection_id": "b2f3f3c4-7c9f-4d91-8a9a-1f45d2a7e001",
  "image_id": "9a1c3b20-1c4f-4488-90b5-091b2ce01122",
  "media_type": "image",
  "original_filename": "pothole_frame_01.png",
  "mime_type": "image/png",
  "file_size_bytes": 184320,
  "sha256_checksum": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "storage_backend": "local",
  "storage_key": "inspections/b2f3f3c4-7c9f-4d91-8a9a-1f45d2a7e001/d5e7f1a2-3b4c-4d5e-9f01-23456789abcd.png",
  "status": "uploaded",
  "cv_pipeline_status": "not_integrated"
}
```

---

### 8. `GET /api/v1/ai/status`
Reports honest readiness across Gemini, all 5 CV service interfaces, all 3 logical agents, and the RAG pipeline.

- **Response (`200 OK`, `AIStatusResponse`):**
```json
{
  "gemini": {
    "configured": false,
    "model": "gemini-2.5-flash",
    "sdk": "google-genai",
    "status": "unconfigured",
    "rate_limit_rpm": 30
  },
  "cv_services": [
    {
      "name": "PotholeDetectionService",
      "status": "not_integrated",
      "ready": false,
      "target_stack": "Ultralytics YOLO",
      "message": "YOLO detection weights are not integrated; interface prepared for future Ultralytics inference without auto-downloading weights.",
      "cv_auto_measure_ready": false
    }
  ],
  "agents": [
    { "name": "RoadInspectionAgent", "langgraph_ready": true, "status": "awaiting_gemini_key" },
    { "name": "MeasurementEstimationAgent", "langgraph_ready": true, "status": "awaiting_gemini_key" },
    { "name": "ReportKnowledgeAgent", "langgraph_ready": true, "status": "awaiting_gemini_key" }
  ],
  "rag": {
    "status": "architecture_ready",
    "vector_backend": "pgvector_prepared",
    "embeddings_configured": false,
    "retriever_configured": false
  }
}
```

---

### 9. `POST /api/v1/estimates/calculate`
Executes deterministic repair material volume, mass, allowance, and cost calculations using pure Python arithmetic (zero LLM calls).

- **Request Body (`EstimateCalculateRequest`):**
  - `shape_mode`: `"rectangular" | "elliptical" | "pixel_depth_grid"` (default `"rectangular"`)
  - `length`, `width`, `depth`: `number | null` (`> 0` when provided; **required** for `rectangular`/`elliptical`, **optional** override for `pixel_depth_grid`)
  - `dimension_unit`: `"mm" | "cm" | "m" | "in" | "ft"` (default `"m"`)
  - `length_unit`, `width_unit`, `depth_unit`: optional per-axis unit overrides falling back to `dimension_unit`
  - `depth_grid_m`: `number[][] | null` (**required** for `pixel_depth_grid`; 2D matrix of non-negative depths in meters)
  - `mask_grid`: `boolean[][] | null` (optional binary mask matching `depth_grid_m`)
  - `pixel_gsd_mm`: `number | null` (`> 0`, **required** for `pixel_depth_grid`)
  - `material_code`: `string` (default `"hot_mix_asphalt"`; canonical presets: `hot_mix_asphalt`, `cold_mix_asphalt`, `polymer_modified_bitumen`, `rapid_set_concrete`, `bitumen_tack_coat`, plus aliases or custom code with `compacted_density`)
  - `compacted_density`: `number | null` (`> 0`; optional override or required for custom `material_code`)
  - `density_unit`: `"kg/m3" | "g/cm3" | "t/m3" | "lb/ft3"` (default `"kg/m3"`)
  - `material_price`: `number | null` (`>= 0`; optional override; defaults to `0.0` for unknown custom material if omitted)
  - `price_unit`: `"per_kg" | "per_tonne" | "per_lb"` (default `"per_kg"`)
  - `currency`: 3-letter ISO code (default `"USD"`, normalized uppercase)
  - `compaction_allowance_pct`: `number | null` (`0.0..100.0`; defaults to preset allowance or `10.0`)
  - `wastage_allowance_pct`: `number | null` (`0.0..100.0`; defaults to preset allowance or `5.0`)
  - `measurement_verification_status`: `"estimated" | "physically_verified"` (default `"estimated"`)
  - `calibration_reference`: `string | null` (`max_length=200`)
  - `pothole_id`: `UUID | null` (verified against `potholes.id` when `persist=true`)
  - `persist`: `boolean` (default `false`; when `true`, saves an `Estimate` row in DB)

- **Response (`200 OK`, `EstimateCalculateResponse`):**
  Returns `material_code`, `material_name`, `shape_mode`, `normalized_dimensions_m` (`{ length_m, width_m, depth_m }`), `volume_m3`, `compacted_density_kg_m3`, `compaction_allowance_pct`, `wastage_allowance_pct`, `applicable_allowance_factor`, `base_mass_kg`, `mass_kg`, `mass_tonnes`, `price_per_kg`, `estimated_cost`, `currency`, `measurement_verification_status`, `calibration_reference`, `breakdown`, `assumptions`, `formula_summary`, and `estimate_id` (`UUID | null`).

- **Error Responses:** `404 NOT_FOUND` (if `persist=true` and `pothole_id` is missing), `422 VALIDATION_ERROR`, `503 DATABASE_UNAVAILABLE` (if `persist=true` and DB is unavailable)

---

### 10. `POST /api/v1/chat`
Routes an engineering question through `AgentOrchestrator` to one of the 3 logical agents (`RoadInspectionAgent`, `MeasurementEstimationAgent`, `ReportKnowledgeAgent`) backed by `GeminiService` and optional `RAGPipeline`.

- **Request Body (`ChatRequest`):**
  - `message`: `string` (**required**, 1–8000 non-whitespace chars)
  - `agent_role`: `"auto" | "road_inspection" | "measurement_estimation" | "report_knowledge"` (default `"auto"`)
  - `inspection_id`: `UUID | null` (optional best-effort inspection metadata context lookup)
  - `use_rag`: `boolean` (default `false`)
  - `conversation_history`: `Array<{ role: "user" | "assistant" | "system", content: string }>` (`max_length=20`)

- **Response (`200 OK`, `ChatResponse`):**
```json
{
  "reply": "...",
  "agent_used": "RoadInspectionAgent",
  "model": "gemini-2.5-flash",
  "rag_context_used": false,
  "rag_status": "disabled",
  "citations": [],
  "warnings": [
    "Automated CV detection/segmentation models are not_integrated; no synthetic bounding boxes or depth maps were generated."
  ],
  "timestamp": "2026-12-07T12:40:00Z"
}
```
- **Error Responses:**
  - `503 AI_NOT_CONFIGURED` when `GEMINI_API_KEY` is blank or placeholder
  - `429 AI_RATE_LIMITED` when `GEMINI_RATE_LIMIT_RPM` is exceeded
  - `502 AI_SERVICE_ERROR` on upstream Gemini errors
  - `422 VALIDATION_ERROR` on invalid request payload
