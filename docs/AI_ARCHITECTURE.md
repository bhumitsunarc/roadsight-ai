# AI, Computer Vision, RAG & Deterministic Estimation Architecture (`docs/AI_ARCHITECTURE.md`)

RoadSight AI separates probabilistic AI/CV reasoning from deterministic civil engineering arithmetic. All services under `backend/app/services/` are DB-decoupled and operate purely on Pydantic DTOs.

---

## 1. Deterministic Material Estimation Engine (`backend/app/services/estimation/`)

**Strict Rule:** Gemini and other LLMs are **never** permitted to invent pothole dimensions, compacted densities, unit prices, or repair costs. All numerical estimation runs deterministically in Python (`MaterialEstimationEngine.calculate()`).

### 1.1 Unit Normalization (`units.py`)
All inputs are validated as finite, positive (dimensions, density) or non-negative (price) numbers and converted to canonical SI units:
- **Length -> meters (`m`):** `mm` (`× 0.001`), `cm` (`× 0.01`), `m` (`× 1.0`), `in` (`× 0.0254`), `ft` (`× 0.3048`). Independent per-axis units (`length_unit`, `width_unit`, `depth_unit`) override `dimension_unit`.
- **Density -> `kg/m³`:** `kg/m3` (`× 1.0`), `g/cm3` (`× 1000.0`), `t/m3` (`× 1000.0`), `lb/ft3` (`× 16.01846337396`).
- **Price -> `per_kg`:** `per_kg` (`× 1.0`), `per_tonne` (`× 0.001`), `per_lb` (`× 2.20462262185`).

### 1.2 Volume Calculation Modes (`engine.py`, `depth_integration.py`)
1. **`rectangular`:**
   $$\text{SurfaceArea}_{m^2} = L_m \times W_m, \qquad V_{m^3} = L_m \times W_m \times D_m$$
2. **`elliptical`:**
   $$\text{SurfaceArea}_{m^2} = \frac{\pi}{4} \times L_m \times W_m, \qquad V_{m^3} = \frac{\pi}{4} \times L_m \times W_m \times D_m$$
3. **`pixel_depth_grid` (Irregular Cavity Riemann Integration via `integrate_depth_grid`):**
   - Inputs: rectangular 2D matrix `depth_grid_m` ($M \times N$ non-negative finite depths in meters), optional boolean `mask_grid` ($M \times N$), and `pixel_gsd_mm` (ground sampling distance in mm/pixel, $> 0$).
   - Cell area: $A_{\text{px}} = \left(\frac{\text{pixel\_gsd\_mm}}{1000.0}\right)^2\ \text{m}^2$.
   - Integrated volume:
     $$V_{m^3} = \sum_{(r,c) \in \text{mask}} \text{depth\_grid\_m}[r][c] \times A_{\text{px}}$$
   - Also computes `surface_area_m2`, `bounding_length_m`, `bounding_width_m`, `max_depth_m`, `mean_depth_m`, and `masked_cell_count`, raising `DepthIntegrationError` (`422`) on ragged grids, negative/non-finite depths, empty masks, or zero volume.

### 1.3 Allowance, Mass & Cost Formulas
$$\text{compaction\_factor} = 1 + \frac{\text{compaction\_allowance\_pct}}{100}$$
$$\text{wastage\_factor} = 1 + \frac{\text{wastage\_allowance\_pct}}{100}$$
$$\text{applicable\_allowance\_factor} = \text{compaction\_factor} \times \text{wastage\_factor}$$
$$\text{base\_mass\_kg} = V_{m^3} \times \rho_{\text{compacted}}$$
$$\text{mass\_kg} = \text{base\_mass\_kg} \times \text{applicable\_allowance\_factor}, \qquad \text{mass\_tonnes} = \frac{\text{mass\_kg}}{1000}$$
$$\text{estimated\_cost} = \text{round}\left(\text{mass\_kg} \times \text{price\_per\_kg},\ 2\right)$$

### 1.4 Reference Material Presets (`materials.py` & `app/core/constants.py`)

| `code` | Name | Compacted Density | Default Price (`USD/kg`) | Compaction Allowance | Wastage Allowance |
|---|---|---:|---:|---:|---:|
| `hot_mix_asphalt` | Hot Mix Asphalt (HMA) | `2350.0 kg/m³` | `$0.14` | `10.0%` | `5.0%` |
| `cold_mix_asphalt` | Cold Mix Asphalt | `2150.0 kg/m³` | `$0.22` | `8.0%` | `5.0%` |
| `polymer_modified_bitumen` | Polymer Modified Bitumen (PMB) | `2400.0 kg/m³` | `$0.28` | `10.0%` | `5.0%` |
| `rapid_set_concrete` | Rapid-Set Concrete Patch | `2280.0 kg/m³` | `$0.32` | `5.0%` | `5.0%` |
| `bitumen_tack_coat` | Bitumen Tack Coat Emulsion | `1020.0 kg/m³` | `$0.95` | `0.0%` | `8.0%` |

Aliases supported: `cold_patch_asphalt` -> `cold_mix_asphalt`, `polymer_modified_asphalt` -> `polymer_modified_bitumen`, `concrete_patch` -> `rapid_set_concrete`, `tack_coat_emulsion` -> `bitumen_tack_coat`. Custom `material_code` values are accepted when `compacted_density` is explicitly supplied.

### 1.5 Estimated vs. Physically Verified Separation
Every request and response carries `measurement_verification_status` (`"estimated"` or `"physically_verified"`) plus optional `calibration_reference`. When marked `"estimated"`, the output `assumptions` array explicitly warns that dimensions have not been field-verified prior to dispatch.

---

## 2. Gemini SDK Service (`backend/app/services/ai/`)

- **SDK:** Official `google-genai` (`from google import genai`, `from google.genai import types`).
- **Configuration:** `GEMINI_API_KEY` (placeholder-checked), `GEMINI_MODEL` (default `"gemini-2.5-flash"`), `GEMINI_RATE_LIMIT_RPM` (default `30`).
- **Capabilities (`GeminiService`):**
  - `is_configured() -> bool`: Rejects empty strings and placeholder prefixes (`your-`, `replace-`, `changeme`, `dummy`, `<`).
  - `generate_text(...) -> GeminiTextResult`: Text generation with optional `system_instruction`, `temperature`, and `conversation_history`.
  - `generate_structured(prompt, response_schema=...)`: Enforces `response_mime_type="application/json"` and `response_schema` validated into a Pydantic v2 model.
  - `analyze_image(image_bytes, mime_type, prompt, response_schema=...)`: Multimodal `types.Part.from_bytes(...)` requests for `image/*` payloads.
- **Rate Limiter (`rate_limiter.py`):** Thread-safe sliding-window `RateLimiter` (`deque` + `threading.Lock` + monotonic clock) raising `GeminiRateLimitError` (`429 AI_RATE_LIMITED` with `retry_after_seconds`) when RPM capacity is exhausted.
- **Unconfigured Handling:** Calling Gemini without a real key raises `GeminiNotConfiguredError` (`503 AI_NOT_CONFIGURED`)—never returns mocked AI prose.

---

## 3. Computer Vision Service Interfaces (`backend/app/services/cv/`)

Five abstract base classes (`interfaces.py`) and honest stubs (`stubs.py`) define the Phase 2 CV pipeline contract. **No YOLO or Depth Anything V2 weights are auto-downloaded**, and no fake detections are generated.

| Interface | Stub Class | Target Stack | Current Behavior (`GET /api/v1/ai/status`) |
|---|---|---|---|
| `PotholeDetectionService` | `StubPotholeDetectionService` | Ultralytics YOLO | `status="not_integrated"`, `ready=false`; `detect()` raises `CVModelNotIntegratedError` (`501`) |
| `PotholeSegmentationService` | `StubPotholeSegmentationService` | YOLO-seg / SAM + OpenCV | `status="not_integrated"`, `ready=false`; `segment()` raises `CVModelNotIntegratedError` (`501`) |
| `DepthEstimationService` | `StubDepthEstimationService` | Depth Anything V2 | `status="not_integrated"`, `ready=false`; `estimate_depth()` raises `CVModelNotIntegratedError` (`501`) |
| `MeasurementService` | `StubMeasurementService` | OpenCV calibration + `depth_integration.py` | `status="not_integrated"`, `ready=false`; raises `501` unless explicit `depth_grid_m` + `pixel_gsd_mm` are passed (then runs deterministic `integrate_depth_grid` marked `uncalibrated`/`estimated`) |
| `MaterialEstimationService` | `DeterministicMaterialEstimationService` | Deterministic `MaterialEstimationEngine` | `status="not_integrated"`, `cv_auto_measure_ready=false` (estimation engine itself is operational for explicit inputs) |

---

## 4. Three Logical Agents (`backend/app/services/agents/`)

All three agents inherit `BaseAgent` (`base.py`), operate on a LangGraph-compatible `AgentState` `TypedDict`, and expose `.to_langgraph_node()` returning a pure `Callable[[AgentState], AgentState]` ready for `langgraph.graph.StateGraph` compilation in Phase 4.

1. **`RoadInspectionAgent` (`road_inspection.py`):** Coordinates inspection intake context, multimodal image analysis (when `image_bytes` supplied), and visual triage via `GeminiService`. Always appends a warning that automated CV models are `not_integrated`.
2. **`MeasurementEstimationAgent` (`measurement_estimation.py`):** When `estimation_request` is present in `AgentState`, invokes `MaterialEstimationEngine` directly (`model="deterministic-estimation-engine"`). For conversational queries, uses `GeminiService` with strict instructions never to invent dimensions, densities, or costs.
3. **`ReportKnowledgeAgent` (`report_knowledge.py`):** Drafts inspection narratives and, when `use_rag=True`, delegates to `RAGPipeline.retrieve_and_answer(...)`.

**Routing (`AgentOrchestrator` in `orchestrator.py`):**
- Explicit `requested_role` (`road_inspection`, `measurement_estimation`, `report_knowledge`) routes directly.
- `"auto"` routes `estimation_request != None` -> `MeasurementEstimationAgent`, `use_rag=True` -> `ReportKnowledgeAgent`, or deterministic keyword sets (`MEASUREMENT_KEYWORDS`, `REPORT_KNOWLEDGE_KEYWORDS`), defaulting to `RoadInspectionAgent`.

---

## 5. RAG Pipeline Architecture (`backend/app/services/rag/`)

1. **Extraction (`extractors.py` -> `DocumentExtractor`):**
   - **Native:** `.txt`, `.md`, `.markdown`, `.csv`, `.json`.
   - **Optional parsers:** `.pdf` (`pypdf`), `.docx` (`python-docx`), `.xlsx`/`.xlsm` (`openpyxl`) via `uv sync --extra rag`. Missing parsers raise `ExtractorDependencyError` (`400`) with install hints.
2. **Chunking (`chunker.py` -> `TextChunker`):** Deterministic sliding-window splitter (`chunk_size=1000`, `overlap=150`) aligning breaks at newlines/spaces and estimating tokens (`ceil(len / 4)`).
3. **Embeddings (`embeddings.py` -> `GeminiEmbeddingProvider`):** Uses `google-genai` `embed_content` with `GEMINI_EMBEDDING_MODEL` (`text-embedding-004`). Raises `EmbeddingNotConfiguredError` (`503`) if `GEMINI_API_KEY` is absent; never generates random vectors.
4. **Vector Retrieval (`retriever.py` -> `PgVectorRetriever`):** Builds parameterized cosine-distance (`<=>`) SQL joining `document_chunks` and `knowledge_documents` with optional `project_id`, `document_type`, and `jurisdiction` filters. Reports `status="unconfigured"` with empty `chunks` when PostgreSQL + `pgvector` or an executor are unavailable.
5. **Pipeline (`pipeline.py` -> `RAGPipeline`):** Provides `ingest_document(...)` and `retrieve_and_answer(...)`. Reports `rag_context_used=False`, `rag_status="unconfigured"`, `citations=[]`, and explicit warnings when embeddings or pgvector are not configured.
