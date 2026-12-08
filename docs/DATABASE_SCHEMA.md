# Database Schema (`docs/DATABASE_SCHEMA.md`)

RoadSight AI uses synchronous SQLAlchemy 2.x (`backend/app/models/`, `backend/app/db/`) and Alembic (`backend/alembic/versions/0001_initial_schema.py`) to manage **13 relational tables**.

---

## 1. Cross-Dialect Portability & Storage Policy

### Synchronous SQLAlchemy 2.x & Dialects
- **PostgreSQL (`postgresql+psycopg://...`):** Production and staging target using `psycopg[binary]`, native `UUID(as_uuid=True)`, `JSONB`, and optional `PostGIS` / `pgvector` extensions.
- **SQLite (`sqlite:///./storage/roadsight_dev.db`):** Default zero-setup local development and test database using Python's built-in `sqlite3`, `check_same_thread=False`, and `PRAGMA foreign_keys=ON` enabled on every connection.

### Portable Column Types (`app/db/types.py`)
| Custom Type | PostgreSQL Mapping | SQLite Mapping | Purpose |
|---|---|---|---|
| `GUID` | `UUID(as_uuid=True)` | `CHAR(36)` (hyphenated UUID string) | Primary keys & foreign keys across all 13 tables |
| `JSONDict` | `JSONB` | `JSON` | Metadata, GeoJSON, polygons, estimation breakdowns & assumptions |
| `EmbeddingVector(768)` | `Text` (JSON float array) + optional `embedding_vector vector(768)` column | `Text` (JSON float array) | Portable vector representation when `pgvector` is absent |

### Explicit Binary Storage Policy
**Large binary images, videos, and document files MUST NEVER be stored directly in PostgreSQL (`BYTEA` / `LargeBinary`).**
All binary media resides in `StorageBackend` (`LocalDiskStorageBackend` or `S3StorageBackend`). Relational tables (`inspection_images`, `reports`, `knowledge_documents`) store only `storage_backend`, `storage_key`, `sha256_checksum`, `file_size_bytes`, and `mime_type` metadata.

---

## 2. Entity-Relationship Overview

```text
users
  ├──< projects (owner_id, SET NULL)
  ├──< inspections (created_by_id, SET NULL)
  ├──< estimates (created_by_id, SET NULL)
  ├──< reports (created_by_id, SET NULL)
  └──< knowledge_documents (uploaded_by_id, SET NULL)

projects
  ├──< roads (project_id, CASCADE)
  ├──< inspections (project_id, SET NULL)
  ├──< reports (project_id, SET NULL)
  └──< knowledge_documents (project_id, SET NULL)

roads
  ├──< inspections (road_id, SET NULL)
  └──< potholes (road_id, SET NULL)

inspections
  ├──< inspection_images (inspection_id, CASCADE)
  ├──< potholes (inspection_id, CASCADE)
  ├──< estimates (inspection_id, SET NULL)
  └──< reports (inspection_id, SET NULL)

inspection_images ──< potholes (image_id, SET NULL)

potholes
  ├──< measurements (pothole_id, CASCADE)
  └──< estimates (pothole_id, SET NULL)

measurements ──< estimates (measurement_id, SET NULL)

materials
  ├──< material_prices (material_id, CASCADE)
  └──< estimates (material_id, SET NULL)

knowledge_documents ──< document_chunks (document_id, CASCADE)
```

---

## 3. Shared Mixins (`app/db/base.py`)

Every table inherits:
- `UUIDPrimaryKeyMixin`: `id` (`GUID`, primary key, default `uuid.uuid4`)
- `TimestampMixin`: `created_at` (`DateTime(timezone=True)`, `server_default=func.now()`, non-null) and `updated_at` (`DateTime(timezone=True)`, `server_default=func.now()`, `onupdate=utc_now`, non-null)
- Unified constraint naming convention (`NAMING_CONVENTION`: `pk_`, `fk_`, `ix_`, `uq_`, `ck_`).

---

## 4. Complete Table Reference (13 Tables)

### 1. `users` (`User`)
Platform operator profiles synchronized with Clerk or local preview accounts.
- **Columns:** `id` (PK), `clerk_user_id` (`String(128)`, nullable, unique index), `email` (`String(255)`, not null, unique index), `full_name` (`String(200)`), `role` (`String(50)`, default `"engineer"`, not null), `organization` (`String(200)`), `is_active` (`Boolean`, default `True`, not null), timestamps.

### 2. `projects` (`Project`)
Road maintenance programs or municipal corridor projects.
- **Columns:** `id` (PK), `owner_id` (FK -> `users.id`, `SET NULL`, indexed), `name` (`String(200)`, not null), `code` (`String(64)`, nullable, unique index), `region` (`String(120)`), `jurisdiction` (`String(120)`), `status` (`String(32)`, default `"active"`, not null, indexed), `description` (`Text`), timestamps.

### 3. `roads` (`Road`)
Monitored road corridors or arterial segments.
- **Columns:** `id` (PK), `project_id` (FK -> `projects.id`, `CASCADE`, indexed), `name` (`String(200)`, not null, indexed), `road_code` (`String(64)`, indexed), `surface_type` (`String(64)`, default `"asphalt"`, not null), `length_km` (`Float`), `lanes` (`Integer`), `start_lat` (`Float`), `start_lng` (`Float`), `end_lat` (`Float`), `end_lng` (`Float`), `route_geojson` (`JSONDict`), timestamps.
- **Optional PostGIS column (Postgres + PostGIS only):** `route_geom geometry(LineString, 4326)` with GiST index `ix_roads_route_geom`.

### 4. `inspections` (`Inspection`)
Road damage inspection events capturing field metadata and location.
- **Columns:** `id` (PK), `project_id` (FK -> `projects.id`, `SET NULL`, indexed), `road_id` (FK -> `roads.id`, `SET NULL`, indexed), `created_by_id` (FK -> `users.id`, `SET NULL`, indexed), `title` (`String(200)`, not null), `description` (`Text`), `road_name_snapshot` (`String(200)`), `inspector_name` (`String(120)`), `status` (`String(32)`, default `"pending"`, not null, indexed), `capture_source` (`String(32)`, default `"manual_upload"`, not null), `latitude` (`Float`), `longitude` (`Float`), `geometry_geojson` (`JSONDict`), `weather_conditions` (`String(100)`), `captured_at` (`DateTime(timezone=True)`), `metadata_json` (`JSONDict`, default `{}`, not null), timestamps.
- **Composite Indexes:** `ix_inspections_status_created_at (status, created_at)`, `ix_inspections_project_id_road_id (project_id, road_id)`.
- **Check Constraints:** `latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)`, `longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)`.
- **Optional PostGIS column (Postgres + PostGIS only):** `geom geometry(Point, 4326)` with GiST index `ix_inspections_geom`.

### 5. `inspection_images` (`InspectionImage`)
Metadata for uploaded images and videos stored in `StorageBackend` (contains zero binary columns).
- **Columns:** `id` (PK), `inspection_id` (FK -> `inspections.id`, `CASCADE`, not null, indexed), `media_type` (`String(16)`, default `"image"`, not null), `original_filename` (`String(255)`, not null), `mime_type` (`String(100)`, not null), `file_size_bytes` (`BigInteger`, not null), `sha256_checksum` (`String(64)`, not null, indexed), `storage_backend` (`String(32)`, default `"local"`, not null), `storage_key` (`String(512)`, not null, unique constraint `uq_inspection_images_storage_key`), `width_px` (`Integer`), `height_px` (`Integer`), `duration_seconds` (`Float`), `latitude` (`Float`), `longitude` (`Float`), `captured_at` (`DateTime(timezone=True)`), `calibration_status` (`String(32)`, default `"uncalibrated"`, not null), `exif_metadata` (`JSONDict`), timestamps.
- **Check Constraints:** `file_size_bytes >= 0`, `media_type IN ('image', 'video')`.

### 6. `potholes` (`Pothole`)
Detected or manually logged pothole defects.
- **Columns:** `id` (PK), `inspection_id` (FK -> `inspections.id`, `CASCADE`, not null, indexed), `image_id` (FK -> `inspection_images.id`, `SET NULL`, indexed), `road_id` (FK -> `roads.id`, `SET NULL`, indexed), `label` (`String(64)`, default `"pothole"`, not null), `severity` (`String(32)`, default `"medium"`, not null, indexed), `confidence_score` (`Float`), `detection_source` (`String(64)`, default `"manual"`, not null), `bbox_json` (`JSONDict`), `segmentation_polygon_json` (`JSONDict`), `latitude` (`Float`), `longitude` (`Float`), `geometry_geojson` (`JSONDict`), `repair_status` (`String(32)`, default `"open"`, not null, indexed), `notes` (`Text`), timestamps.
- **Check Constraints:** `confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)`, `latitude` and `longitude` bounds.
- **Optional PostGIS column (Postgres + PostGIS only):** `geom geometry(Point, 4326)` with GiST index `ix_potholes_geom`.

### 7. `measurements` (`Measurement`)
Physical or estimated dimensional measurements for a pothole.
- **Columns:** `id` (PK), `pothole_id` (FK -> `potholes.id`, `CASCADE`, not null, indexed), `length_m` (`Float`, not null), `width_m` (`Float`, not null), `depth_m` (`Float`, not null), `surface_area_m2` (`Float`), `volume_m3` (`Float`, not null), `methodology` (`String(64)`, default `"rectangular_prism"`, not null), `verification_status` (`String(32)`, default `"estimated"`, not null, indexed), `calibration_status` (`String(32)`, default `"uncalibrated"`, not null), `calibration_reference` (`String(200)`), `confidence_score` (`Float`), `pixel_gsd_mm` (`Float`), `raw_inputs_json` (`JSONDict`), timestamps.
- **Check Constraints:** `length_m > 0`, `width_m > 0`, `depth_m > 0`, `volume_m3 > 0`.

### 8. `materials` (`Material`)
Reference catalog of road repair materials.
- **Columns:** `id` (PK), `code` (`String(64)`, not null, unique index), `name` (`String(150)`, not null), `category` (`String(64)`, default `"asphalt"`, not null), `compacted_density_kg_m3` (`Float`, not null), `default_compaction_allowance_pct` (`Float`, default `10.0`, not null), `default_wastage_allowance_pct` (`Float`, default `5.0`, not null), `unit_of_measure` (`String(16)`, default `"kg"`, not null), `specifications` (`Text`), `is_active` (`Boolean`, default `True`, not null), timestamps.
- **Check Constraint:** `compacted_density_kg_m3 > 0`.

### 9. `material_prices` (`MaterialPrice`)
Regional and currency-tagged unit pricing schedule per material.
- **Columns:** `id` (PK), `material_id` (FK -> `materials.id`, `CASCADE`, not null, indexed), `region` (`String(120)`, default `"global"`, not null), `currency` (`String(3)`, default `"USD"`, not null), `price_per_kg` (`Numeric(12, 4)`, not null), `supplier_name` (`String(150)`), `effective_from` (`DateTime(timezone=True)`), `effective_to` (`DateTime(timezone=True)`), `is_current` (`Boolean`, default `True`, not null, indexed), timestamps.
- **Check Constraint:** `price_per_kg >= 0`.

### 10. `estimates` (`Estimate`)
Immutable calculation snapshots produced by the deterministic estimation engine.
- **Columns:** `id` (PK), `inspection_id` (FK -> `inspections.id`, `SET NULL`, indexed), `pothole_id` (FK -> `potholes.id`, `SET NULL`, indexed), `measurement_id` (FK -> `measurements.id`, `SET NULL`, indexed), `material_id` (FK -> `materials.id`, `SET NULL`, indexed), `created_by_id` (FK -> `users.id`, `SET NULL`, indexed), `material_code` (`String(64)`, not null), `material_name` (`String(150)`, not null), `volume_m3` (`Float`, not null), `compacted_density_kg_m3` (`Float`, not null), `compaction_allowance_pct` (`Float`, not null), `wastage_allowance_pct` (`Float`, not null), `applicable_allowance_factor` (`Float`, not null), `mass_kg` (`Float`, not null), `price_per_kg` (`Numeric(12, 4)`, not null), `estimated_cost` (`Numeric(14, 2)`, not null), `currency` (`String(3)`, default `"USD"`, not null), `verification_status` (`String(32)`, default `"estimated"`, not null), `breakdown_json` (`JSONDict`, not null), `assumptions_json` (`JSONDict`, not null), timestamps.
- **Check Constraints:** `volume_m3 > 0`, `mass_kg > 0`, `estimated_cost >= 0`.

### 11. `reports` (`Report`)
Inspection summary and material dispatch report metadata.
- **Columns:** `id` (PK), `project_id` (FK -> `projects.id`, `SET NULL`, indexed), `inspection_id` (FK -> `inspections.id`, `SET NULL`, indexed), `created_by_id` (FK -> `users.id`, `SET NULL`, indexed), `title` (`String(200)`, not null), `report_type` (`String(50)`, default `"inspection_summary"`, not null), `status` (`String(32)`, default `"draft"`, not null, indexed), `summary_markdown` (`Text`), `ai_narrative` (`Text`), `totals_json` (`JSONDict`), `export_storage_key` (`String(512)`), `generated_at` (`DateTime(timezone=True)`), timestamps.

### 12. `knowledge_documents` (`KnowledgeDocument`)
Engineering specifications, DOT manuals, and SOPs ingested for RAG retrieval.
- **Columns:** `id` (PK), `project_id` (FK -> `projects.id`, `SET NULL`, indexed), `uploaded_by_id` (FK -> `users.id`, `SET NULL`, indexed), `title` (`String(255)`, not null), `document_type` (`String(50)`, default `"specification"`, not null, indexed), `source_filename` (`String(255)`, not null), `mime_type` (`String(100)`, not null), `storage_key` (`String(512)`, not null), `jurisdiction` (`String(120)`), `ingestion_status` (`String(32)`, default `"pending"`, not null, indexed), `chunk_count` (`Integer`, default `0`, not null), `metadata_json` (`JSONDict`), timestamps.
- **Check Constraint:** `chunk_count >= 0`.

### 13. `document_chunks` (`DocumentChunk`)
Text segments and embedding metadata linked to `knowledge_documents`.
- **Columns:** `id` (PK), `document_id` (FK -> `knowledge_documents.id`, `CASCADE`, not null, indexed), `chunk_index` (`Integer`, not null), `content` (`Text`, not null), `token_count` (`Integer`), `embedding_model` (`String(100)`), `embedding_dimensions` (`Integer`), `embedding_json` (`EmbeddingVector(768)`), `metadata_json` (`JSONDict`), timestamps.
- **Constraints:** `UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx")`, `CheckConstraint("chunk_index >= 0")`.
- **Optional pgvector column (Postgres + pgvector only):** `embedding_vector vector(768)` with HNSW cosine-ops index `ix_document_chunks_embedding_vector`.

---

## 5. Alembic Migrations & Conditional Extensions (`0001_initial_schema.py`)

`alembic/env.py` runs synchronously using `engine_from_config` with `render_as_batch=is_sqlite` and `PRAGMA foreign_keys=ON` for SQLite.

In `0001_initial_schema.py`:
1. All 13 base tables are created using cross-dialect types (`GUID`, `JSONDict`, `EmbeddingVector`).
2. Only when `bind.dialect.name == "postgresql"`, the migration queries `pg_available_extensions` for `'postgis'` and `'vector'`:
   - If `postgis` is available: executes `CREATE EXTENSION IF NOT EXISTS postgis` and adds `route_geom` (`roads`), `geom` (`inspections`), and `geom` (`potholes`) with GiST indexes.
   - If `vector` is available: executes `CREATE EXTENSION IF NOT EXISTS vector` and adds `embedding_vector vector(768)` + HNSW cosine index on `document_chunks`.
3. `downgrade()` cleanly drops conditional columns/indexes before dropping all 13 tables in reverse dependency order.

---

## 6. Idempotent Catalog Seeding (`app/db/init_db.py`)

At startup on SQLite (or when `init_db()` is called after PostgreSQL migrations), `seed_reference_materials()` idempotently inserts only the 5 reference repair materials (`hot_mix_asphalt`, `cold_mix_asphalt`, `polymer_modified_bitumen`, `rapid_set_concrete`, `bitumen_tack_coat`) and their default `"global"` / `"USD"` `material_prices` rows. No synthetic users, projects, roads, inspections, or potholes are ever inserted into the database.
