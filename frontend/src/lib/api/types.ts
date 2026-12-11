export type InspectionStatus =
  | "pending"
  | "uploaded"
  | "processing"
  | "completed"
  | "failed";

export type CaptureSource = "dashcam" | "drone" | "mobile" | "manual_upload";

export type DimensionUnit = "mm" | "cm" | "m" | "in" | "ft";
export type DensityUnit = "kg/m3" | "g/cm3" | "t/m3" | "lb/ft3";
export type PriceUnit = "per_kg" | "per_tonne" | "per_lb";
export type ShapeMode =
  | "rectangular"
  | "elliptical"
  | "bowl_paraboloid"
  | "cross_section"
  | "pixel_depth_grid";
export type VerificationStatus = "estimated" | "physically_verified";
export type AgentRole =
  | "auto"
  | "road_inspection"
  | "measurement_estimation"
  | "report_knowledge";

export interface ApiErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
  request_id?: string;
  timestamp?: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface ApiError {
  status: number;
  code: string;
  message: string;
  details: Record<string, unknown>;
  requestId?: string;
  timestamp?: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface DatabaseHealthResponse {
  status: "healthy" | "unconfigured" | "unreachable";
  configured: boolean;
  reachable: boolean;
  dialect: "postgresql" | "sqlite" | "none" | string;
  latency_ms: number | null;
  extensions: {
    postgis: boolean | null;
    pgvector: boolean | null;
  };
  message: string;
}

export interface SystemInfoResponse {
  app_name: string;
  version: string;
  environment: string;
  python_version: string;
  storage: {
    backend: "local" | "s3" | string;
    max_upload_mb: number;
    allowed_image_types: string[];
    allowed_video_types: string[];
  };
  database: {
    configured: boolean;
    dialect: string;
  };
  features: {
    cv_detection: string;
    cv_segmentation: string;
    depth_estimation: string;
    gemini_llm: "configured" | "unconfigured" | string;
    rag_pipeline: string;
    deterministic_estimator: string;
  };
}

export interface InspectionSummary {
  id: string;
  title: string;
  road_id: string | null;
  project_id: string | null;
  road_name_snapshot?: string | null;
  inspector_name?: string | null;
  status: InspectionStatus;
  capture_source: CaptureSource;
  captured_at: string | null;
  latitude: number | null;
  longitude: number | null;
  image_count: number;
  pothole_count: number;
  created_at: string;
  updated_at: string;
}

export interface InspectionListResponse {
  items: InspectionSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface InspectionListParams {
  page?: number;
  page_size?: number;
  status?: InspectionStatus;
  road_id?: string;
  project_id?: string;
  search?: string;
}

export interface InspectionImageRead {
  id: string;
  inspection_id: string;
  media_type: "image" | "video";
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_checksum: string;
  storage_backend: string;
  storage_key: string;
  download_url_hint?: string | null;
  width_px: number | null;
  height_px: number | null;
  duration_seconds?: number | null;
  calibration_status?: string;
  annotated_image_url?: string | null;
  detection_status?: string;
  detection_error?: string | null;
  cv_model_name?: string | null;
  inference_time_ms?: number | null;
  detected_count?: number;
  last_detected_at?: string | null;
  created_at: string;
}

export interface DetectedPotholeItem {
  pothole_id: string;
  index: number;
  label: string;
  severity: string;
  confidence_score: number | null;
  detection_source: string;
  bbox_json: {
    x?: number;
    y?: number;
    width?: number;
    height?: number;
    x_min?: number;
    y_min?: number;
    x_max?: number;
    y_max?: number;
    x_min_px?: number;
    y_min_px?: number;
    x_max_px?: number;
    y_max_px?: number;
    area_px?: number;
    image_coverage_pct?: number;
  } | null;
  segmentation_polygon_json: {
    polygon_xy?: number[][];
    polygon_normalized?: number[][];
    area_px?: number;
    image_coverage_pct?: number;
  } | null;
  has_mask: boolean;
}

export interface ImageDetectionRequest {
  confidence_threshold?: number;
  iou_threshold?: number;
  force_reprocess?: boolean;
}

export interface ImageDetectionResponse {
  inspection_id: string;
  image_id: string;
  detection_status: string;
  error_message?: string | null;
  reused_existing: boolean;
  original_image_url: string;
  annotated_image_url: string | null;
  model_name?: string | null;
  device?: string | null;
  inference_time_ms?: number | null;
  image_width_px?: number | null;
  image_height_px?: number | null;
  detected_count: number;
  detections: DetectedPotholeItem[];
}

export interface InspectionDetailResponse extends InspectionSummary {
  description: string | null;
  weather_conditions: string | null;
  metadata_json: Record<string, unknown>;
  images: InspectionImageRead[];
  estimate_count: number;
}

export interface InspectionCreateRequest {
  title: string;
  description?: string | null;
  project_id?: string | null;
  road_id?: string | null;
  road_name_snapshot?: string | null;
  inspector_name?: string | null;
  capture_source?: CaptureSource;
  latitude?: number | null;
  longitude?: number | null;
  captured_at?: string | null;
  weather_conditions?: string | null;
  metadata_json?: Record<string, unknown>;
}

export interface InspectionUploadMetadata {
  inspection_id?: string;
  title?: string;
  road_name_snapshot?: string;
  latitude?: number;
  longitude?: number;
  capture_source?: CaptureSource;
}

export interface InspectionUploadResponse {
  inspection_id: string;
  image_id: string;
  media_type: "image" | "video";
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_checksum: string;
  storage_backend: string;
  storage_key: string;
  status: string;
  cv_pipeline_status: "queued_stub" | "not_integrated";
}

export interface CVServiceDescriptor {
  name: string;
  status: "not_integrated" | "operational";
  ready: boolean;
  target_stack: string;
  message: string;
}

export interface AgentDescriptor {
  name: string;
  langgraph_ready: boolean;
  status: string;
}

export interface AIStatusResponse {
  gemini: {
    configured: boolean;
    model: string;
    sdk: string;
    status: "ready" | "unconfigured";
    rate_limit_rpm: number;
  };
  cv_services: CVServiceDescriptor[];
  agents: AgentDescriptor[];
  rag: {
    status: "architecture_ready" | "unconfigured";
    vector_backend: string;
    embeddings_configured: boolean;
  };
}

export interface EstimateCalculateRequest {
  length?: number | null;
  width?: number | null;
  depth?: number | null;
  dimension_unit?: DimensionUnit;
  length_unit?: DimensionUnit | null;
  width_unit?: DimensionUnit | null;
  depth_unit?: DimensionUnit | null;
  shape_mode?: ShapeMode;
  depth_grid_m?: number[][] | null;
  mask_grid?: boolean[][] | null;
  pixel_gsd_mm?: number | null;
  material_code?: string;
  compacted_density?: number | null;
  density_unit?: DensityUnit;
  material_price?: number | null;
  price_unit?: PriceUnit;
  currency?: string;
  compaction_allowance_pct?: number;
  wastage_allowance_pct?: number;
  measurement_verification_status?: VerificationStatus;
  calibration_reference?: string | null;
  pothole_id?: string | null;
  persist?: boolean;
}

export interface EstimateCalculateResponse {
  material_code: string;
  material_name: string;
  normalized_dimensions_m: {
    length_m: number;
    width_m: number;
    depth_m: number;
  };
  volume_m3: number;
  compacted_density_kg_m3: number;
  applicable_allowance_factor: number;
  base_mass_kg: number;
  mass_kg: number;
  mass_tonnes: number;
  price_per_kg: number;
  estimated_cost: number;
  currency: string;
  measurement_verification_status: VerificationStatus;
  breakdown: Record<string, unknown>;
  assumptions: string[];
  formula_summary: Record<string, string>;
  estimate_id: string | null;
}

export interface ChatMessageTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  message: string;
  agent_role?: AgentRole;
  inspection_id?: string | null;
  use_rag?: boolean;
  conversation_history?: ChatMessageTurn[];
}

export interface ChatCitation {
  document_id?: string;
  title?: string;
  chunk_index?: number;
  excerpt?: string;
  score?: number;
}

export interface ChatResponse {
  reply: string;
  agent_used: string;
  model: string;
  rag_context_used: boolean;
  rag_status: "disabled" | "unconfigured" | "ready";
  citations: ChatCitation[];
  warnings: string[];
  timestamp: string;
}

export interface GenericListResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface IDResponse {
  id: string;
}

export interface ProjectRecord {
  id: string;
  owner_id: string | null;
  name: string;
  code: string | null;
  region: string | null;
  jurisdiction: string | null;
  status: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreateRequest {
  name: string;
  code?: string | null;
  region?: string | null;
  jurisdiction?: string | null;
  status?: string;
  description?: string | null;
}

export interface RoadRecord {
  id: string;
  project_id: string | null;
  name: string;
  road_code: string | null;
  surface_type: string;
  length_km: number | null;
  lanes: number | null;
  start_lat: number | null;
  start_lng: number | null;
  end_lat: number | null;
  end_lng: number | null;
  created_at: string;
  updated_at: string;
}

export interface RoadCreateRequest {
  project_id?: string | null;
  name: string;
  road_code?: string | null;
  surface_type?: string;
  length_km?: number | null;
  lanes?: number | null;
  start_lat?: number | null;
  start_lng?: number | null;
}

export interface PotholeLatestEstimate {
  id?: string;
  material_code: string;
  material_name: string;
  mass_kg: number;
  estimated_cost: number;
  currency: string;
  compacted_density_kg_m3?: number;
  compaction_allowance_pct?: number;
  wastage_allowance_pct?: number;
  breakdown_json?: Record<string, unknown> | null;
}

export interface PotholeRecord {
  id: string;
  inspection_id: string;
  image_id: string | null;
  image_url?: string | null;
  annotated_image_url?: string | null;
  road_name?: string | null;
  road_id: string | null;
  label: string;
  severity: "critical" | "high" | "medium" | "low" | string;
  confidence_score: number | null;
  detection_source: string;
  detection_index?: number | null;
  bbox_json: {
    x?: number;
    y?: number;
    width?: number;
    height?: number;
    x_min?: number;
    y_min?: number;
    x_max?: number;
    y_max?: number;
    area_px?: number;
    image_coverage_pct?: number;
  } | null;
  segmentation_polygon_json: {
    polygon_xy?: number[][];
    polygon_normalized?: number[][];
    area_px?: number;
    image_coverage_pct?: number;
  } | null;
  latitude: number | null;
  longitude: number | null;
  gps_source?: string;
  gps_accuracy_m?: number | null;
  gps_is_approximate?: boolean;
  repair_status: "open" | "scheduled" | "in_progress" | "repaired" | string;
  notes: string | null;
  latest_measurement?: MeasurementRecord | null;
  latest_estimate?: PotholeLatestEstimate | null;
  created_at: string;
  updated_at: string;
}

export interface PotholeUpdateRequest {
  repair_status?: string;
  severity?: string;
  notes?: string | null;
}

export interface AnalyzedMaterialItem {
  material_code: string;
  material_name: string;
  role: "primary_fill" | "bonding_coat" | "base_layer";
  calculation_basis?: "compacted_volume" | "treated_surface_area";
  layer_thickness_m?: number | null;
  treated_area_m2?: number | null;
  application_rate_kg_m2?: number | null;
  mass_kg: number;
  mass_tonnes: number;
  volume_m3: number;
  compacted_density_kg_m3: number;
  compaction_allowance_pct: number;
  wastage_allowance_pct: number;
  applicable_allowance_factor: number;
  base_mass_kg?: number;
  price_per_kg: number;
  price_available?: boolean;
  is_indicative_price?: boolean;
  price_source?: string;
  estimated_cost: number;
  currency: string;
  formula?: string;
  suitability_reason?: string;
}

export interface AnalyzedMeasurementSummary {
  length_m: number;
  width_m: number;
  depth_m: number;
  surface_area_m2: number;
  volume_m3: number;
  shape_mode: ShapeMode;
  measurement_source?: string;
  verification_status: string;
  calibration_status: string;
  calibration_method?: string | null;
  calibration_reference?: string | null;
  is_manually_verified?: boolean;
  measurement_confidence?: number;
  volume_formula?: string;
}

export interface RagCitationSummary {
  document_id: string;
  document_title: string;
  source_filename: string;
  content: string;
  score: number;
}

export interface PotholeAnalysisBreakdownItem {
  pothole_id: string;
  index: number;
  label: string;
  severity: "critical" | "high" | "medium" | "low" | string;
  confidence_score: number | null;
  length_m: number;
  width_m: number;
  depth_m: number;
  surface_area_m2: number;
  volume_m3: number;
  total_mass_kg: number;
  estimated_cost: number;
  currency: string;
  primary_material_name: string;
}

export interface PotholeImageAnalysisResponse {
  inspection_id: string;
  image_id: string;
  image_url: string;
  pothole_id: string | null;
  measurement_id: string | null;
  estimate_id: string | null;
  report_id: string | null;
  pothole_detected: boolean;
  damage_type: string;
  severity: "critical" | "high" | "medium" | "low";
  confidence_score: number;
  measurement_confidence?: number;
  recommended_method?: string;
  condition_summary: string;
  material_rationale: string;
  recommendation_reasons?: string[];
  excluded_materials?: Array<{ material_code: string; reason: string }>;
  assumptions?: string[];
  warnings?: string[];
  recommended_repair_steps: string[];
  measurements: AnalyzedMeasurementSummary | null;
  materials: AnalyzedMaterialItem[];
  total_mass_kg: number;
  total_estimated_cost: number;
  currency: string;
  rag_context_used: boolean;
  rag_citations: RagCitationSummary[];
  model_used?: string | null;
  annotated_image_url?: string | null;
  yolo_status?: string | null;
  yolo_detected_count?: number | null;
  yolo_detections?: DetectedPotholeItem[];
  total_potholes?: number;
  estimated_pothole_count?: number;
  pothole_breakdown?: PotholeAnalysisBreakdownItem[];
  gps_latitude?: number | null;
  gps_longitude?: number | null;
  gps_source?: string;
  gps_accuracy_m?: number | null;
  gps_is_approximate?: boolean;
}

export interface PotholeVerifyMeasurementRequest {
  length: number;
  width: number;
  depth: number;
  dimension_unit?: DimensionUnit;
  depth_unit?: DimensionUnit;
  shape_mode?: "bowl_paraboloid" | "elliptical" | "rectangular";
  surface_condition?: "dry" | "damp" | "wet" | "standing_water" | "unknown";
  road_surface_type?: "asphalt" | "concrete" | "composite" | "unpaved";
  traffic_level?: "low" | "medium" | "high" | "highway";
  repair_urgency?: "permanent" | "temporary" | "emergency";
  weather_condition?: "dry_warm" | "cold_wet" | "freezing" | "unknown";
  base_layer_damaged?: boolean;
  preferred_material_code?: string | null;
  calibration_reference?: string;
  currency?: string;
}

export interface KnowledgeDocumentRecord {
  id: string;
  title: string;
  document_type: string;
  source_filename: string;
  mime_type: string;
  ingestion_status: string;
  chunk_count: number;
  jurisdiction: string | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocumentUploadResponse {
  id: string;
  title: string;
  source_filename: string;
  document_type: string;
  ingestion_status: string;
  chunk_count: number;
  embedding_status: string;
  message: string;
}

export interface PotholeCreateRequest {
  inspection_id: string;
  road_id?: string | null;
  label?: string;
  severity?: string;
  latitude?: number | null;
  longitude?: number | null;
  repair_status?: string;
  notes?: string | null;
}

export interface MeasurementRecord {
  id: string;
  pothole_id: string;
  length_m: number;
  width_m: number;
  depth_m: number;
  surface_area_m2: number | null;
  volume_m3: number;
  methodology: string;
  verification_status: VerificationStatus | string;
  calibration_status: string;
  calibration_reference: string | null;
  measurement_source?: string;
  is_manually_verified?: boolean;
  confidence_score: number | null;
  pixel_gsd_mm: number | null;
  assumptions_json?: string[] | null;
  created_at: string;
  updated_at: string;
}

export interface MeasurementCreateRequest {
  pothole_id: string;
  length_m: number;
  width_m: number;
  depth_m: number;
  methodology?: string;
  verification_status?: VerificationStatus;
  calibration_status?: string;
  calibration_reference?: string | null;
}

export interface ReportRecord {
  id: string;
  project_id: string | null;
  inspection_id: string | null;
  title: string;
  report_type: string;
  status: string;
  summary_markdown: string | null;
  ai_narrative: string | null;
  totals_json: Record<string, unknown> | null;
  generated_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReportCreateRequest {
  title: string;
  project_id?: string | null;
  inspection_id?: string | null;
  report_type?: string;
  status?: string;
  summary_markdown?: string | null;
}

export type SpatialEngine = "postgis" | "sqlite_haversine";

export interface GeoPotholeItem {
  pothole_id: string;
  inspection_id: string;
  project_id: string | null;
  road_id: string | null;
  project_name: string | null;
  road_name: string | null;
  inspection_title: string | null;
  label: string;
  severity: "critical" | "high" | "medium" | "low" | string;
  repair_status: string;
  confidence_score: number | null;
  latitude: number;
  longitude: number;
  gps_source: string;
  gps_accuracy_m: number | null;
  gps_is_approximate: boolean;
  distance_m: number | null;
  length_m: number | null;
  width_m: number | null;
  depth_m: number | null;
  surface_area_m2: number | null;
  volume_m3: number | null;
  recommended_material_name: string | null;
  total_mass_kg: number | null;
  estimated_cost: number | null;
  currency: string;
  inspection_date: string;
  image_url: string | null;
  annotated_image_url: string | null;
  geometry_geojson: { type: string; coordinates: number[] } | null;
}

export interface GeoPotholeListResponse {
  items: GeoPotholeItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  spatial_engine: SpatialEngine;
}

export interface GeoInspectionMarkerItem {
  inspection_id: string;
  title: string;
  road_id: string | null;
  project_id: string | null;
  road_name: string | null;
  status: string;
  capture_source: string;
  latitude: number;
  longitude: number;
  gps_source: string;
  gps_accuracy_m: number | null;
  pothole_count: number;
  captured_at: string | null;
  created_at: string;
}

export interface GeoRoadCorridorItem {
  road_id: string;
  project_id: string | null;
  project_name: string | null;
  name: string;
  road_code: string | null;
  surface_type: string;
  length_km: number | null;
  lanes: number | null;
  start_lat: number | null;
  start_lng: number | null;
  end_lat: number | null;
  end_lng: number | null;
  route_geojson: { type: "LineString"; coordinates: number[][] } | null;
  pothole_count: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  potholes_per_km: number | null;
}

export interface GeoRoadListResponse {
  items: GeoRoadCorridorItem[];
  total: number;
  page: number;
  page_size: number;
  spatial_engine: SpatialEngine;
}

export interface GeoHeatmapPoint {
  latitude: number;
  longitude: number;
  weight: number;
  count: number;
  max_severity: string;
}

export interface GeoHeatmapResponse {
  points: GeoHeatmapPoint[];
  total_mapped_potholes: number;
  spatial_engine: SpatialEngine;
}

export interface GeoRoadDamageRankItem {
  road_id: string | null;
  road_name: string;
  pothole_count: number;
  critical_high_count: number;
  total_mass_kg: number;
  length_km: number | null;
  potholes_per_km: number | null;
}

export interface GeoAreaDensityItem {
  zone_label: string;
  center_lat: number;
  center_lng: number;
  pothole_count: number;
  critical_high_count: number;
}

export interface GeoStatisticsResponse {
  total_inspections: number;
  mapped_inspections: number;
  total_potholes: number;
  mapped_potholes: number;
  unmapped_potholes: number;
  inspection_coverage_pct: number;
  severity_distribution: Record<string, number>;
  most_damaged_roads: GeoRoadDamageRankItem[];
  area_density: GeoAreaDensityItem[];
  mapped_total_mass_kg: number;
  mapped_total_cost: number;
  inspection_markers: GeoInspectionMarkerItem[];
  spatial_engine: SpatialEngine;
}

export interface GeoLocationInspectionEntry {
  inspection_id: string;
  title: string;
  road_name: string | null;
  status: string;
  captured_at: string | null;
  created_at: string;
  distance_m: number;
  latitude: number;
  longitude: number;
  pothole_count: number;
  open_potholes: number;
  repaired_potholes: number;
  critical_high_count: number;
  total_volume_m3: number;
  total_mass_kg: number;
}

export interface GeoInspectionHistoryResponse {
  center_lat: number;
  center_lng: number;
  radius_m: number;
  total_inspections: number;
  entries: GeoLocationInspectionEntry[];
  condition_trend: "insufficient_data" | "worsening" | "improving" | "stable";
  pothole_delta: number;
  spatial_engine: SpatialEngine;
}

export interface GeospatialFilterParams {
  page?: number;
  page_size?: number;
  project_id?: string;
  road_id?: string;
  severity?: string;
  repair_status?: string;
  date_from?: string;
  date_to?: string;
  bbox?: string;
}
