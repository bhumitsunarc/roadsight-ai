import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseQueryOptions,
} from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import type {
  AIStatusResponse,
  ApiError,
  ChatRequest,
  ChatResponse,
  DatabaseHealthResponse,
  EstimateCalculateRequest,
  EstimateCalculateResponse,
  GenericListResponse,
  GeoHeatmapResponse,
  GeoInspectionHistoryResponse,
  GeoPotholeListResponse,
  GeoRoadListResponse,
  GeoStatisticsResponse,
  GeospatialFilterParams,
  HealthResponse,
  IDResponse,
  ImageDetectionRequest,
  ImageDetectionResponse,
  InspectionCreateRequest,
  InspectionDetailResponse,
  InspectionListParams,
  InspectionListResponse,
  InspectionUploadMetadata,
  InspectionUploadResponse,
  KnowledgeDocumentRecord,
  KnowledgeDocumentUploadResponse,
  MeasurementCreateRequest,
  MeasurementRecord,
  PotholeCreateRequest,
  PotholeImageAnalysisResponse,
  PotholeRecord,
  PotholeUpdateRequest,
  PotholeVerifyMeasurementRequest,
  ProjectCreateRequest,
  ProjectRecord,
  ReportCreateRequest,
  ReportRecord,
  RoadCreateRequest,
  RoadRecord,
  SystemInfoResponse,
} from "@/lib/api/types";

export const queryKeys = {
  health: ["health"] as const,
  databaseHealth: ["health", "database"] as const,
  systemInfo: ["system", "info"] as const,
  aiStatus: ["ai", "status"] as const,
  inspections: (params?: InspectionListParams) =>
    ["inspections", params ?? {}] as const,
  inspectionDetail: (id: string) => ["inspections", id] as const,
  imageDetections: (imageId: string) => ["inspections", "images", imageId, "detections"] as const,
  projects: (page = 1, pageSize = 50) => ["projects", page, pageSize] as const,
  roads: (page = 1, pageSize = 100) => ["roads", page, pageSize] as const,
  potholes: (params?: { page?: number; page_size?: number; severity?: string }) =>
    ["potholes", params ?? {}] as const,
  measurements: (params?: { page?: number; page_size?: number; pothole_id?: string }) =>
    ["measurements", params ?? {}] as const,
  reports: (page = 1, pageSize = 50) => ["reports", page, pageSize] as const,
  knowledgeDocuments: (page = 1, pageSize = 50) =>
    ["knowledge", "documents", page, pageSize] as const,
  geoPotholes: (params?: GeospatialFilterParams) =>
    ["geospatial", "potholes", params ?? {}] as const,
  geoNearby: (params?: { lat: number; lng: number; radius_m?: number; severity?: string; project_id?: string }) =>
    ["geospatial", "nearby", params ?? {}] as const,
  geoRoads: (projectId?: string) => ["geospatial", "roads", projectId ?? "all"] as const,
  geoHeatmap: (params?: GeospatialFilterParams) =>
    ["geospatial", "heatmap", params ?? {}] as const,
  geoStatistics: (params?: Omit<GeospatialFilterParams, "page" | "page_size" | "bbox" | "severity" | "repair_status">) =>
    ["geospatial", "statistics", params ?? {}] as const,
  geoHistory: (params?: { lat: number; lng: number; radius_m?: number }) =>
    ["geospatial", "history", params ?? {}] as const,
};

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthResponse> {
  const { data } = await apiClient.get<DatabaseHealthResponse>("/health/database");
  return data;
}

export async function fetchSystemInfo(): Promise<SystemInfoResponse> {
  const { data } = await apiClient.get<SystemInfoResponse>("/system/info");
  return data;
}

export async function fetchAiStatus(): Promise<AIStatusResponse> {
  const { data } = await apiClient.get<AIStatusResponse>("/ai/status");
  return data;
}

export async function fetchInspections(
  params?: InspectionListParams
): Promise<InspectionListResponse> {
  const { data } = await apiClient.get<InspectionListResponse>("/inspections", {
    params,
  });
  return data;
}

export async function fetchInspectionDetail(
  inspectionId: string
): Promise<InspectionDetailResponse> {
  const { data } = await apiClient.get<InspectionDetailResponse>(
    `/inspections/${inspectionId}`
  );
  return data;
}

export async function createInspection(
  payload: InspectionCreateRequest
): Promise<InspectionDetailResponse> {
  const { data } = await apiClient.post<InspectionDetailResponse>(
    "/inspections",
    payload
  );
  return data;
}

export async function uploadInspectionMedia(params: {
  file: File;
  metadata?: InspectionUploadMetadata;
  onProgress?: (percent: number) => void;
}): Promise<InspectionUploadResponse> {
  const formData = new FormData();
  formData.append("file", params.file);

  if (params.metadata?.inspection_id) {
    formData.append("inspection_id", params.metadata.inspection_id);
  }
  if (params.metadata?.title) {
    formData.append("title", params.metadata.title);
  }
  if (params.metadata?.road_name_snapshot) {
    formData.append("road_name_snapshot", params.metadata.road_name_snapshot);
  }
  if (typeof params.metadata?.latitude === "number") {
    formData.append("latitude", String(params.metadata.latitude));
  }
  if (typeof params.metadata?.longitude === "number") {
    formData.append("longitude", String(params.metadata.longitude));
  }
  if (params.metadata?.capture_source) {
    formData.append("capture_source", params.metadata.capture_source);
  }

  const { data } = await apiClient.post<InspectionUploadResponse>(
    "/inspections/upload",
    formData,
    {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (evt) => {
        if (evt.total && params.onProgress) {
          const pct = Math.min(100, Math.round((evt.loaded * 100) / evt.total));
          params.onProgress(pct);
        }
      },
    }
  );
  return data;
}

export async function calculateEstimate(
  payload: EstimateCalculateRequest
): Promise<EstimateCalculateResponse> {
  const { data } = await apiClient.post<EstimateCalculateResponse>(
    "/estimates/calculate",
    payload
  );
  return data;
}

export async function sendChatMessage(
  payload: ChatRequest
): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>("/chat", payload);
  return data;
}

export async function fetchImageDetections(
  imageId: string
): Promise<ImageDetectionResponse> {
  const { data } = await apiClient.get<ImageDetectionResponse>(
    `/inspections/images/${imageId}/detections`
  );
  return data;
}

export async function triggerImageDetection(params: {
  imageId: string;
  payload?: ImageDetectionRequest;
}): Promise<ImageDetectionResponse> {
  const { data } = await apiClient.post<ImageDetectionResponse>(
    `/inspections/images/${params.imageId}/detect`,
    params.payload ?? {}
  );
  return data;
}

export function useHealthQuery(
  options?: Omit<UseQueryOptions<HealthResponse, ApiError>, "queryKey" | "queryFn">
) {
  return useQuery<HealthResponse, ApiError>({
    queryKey: queryKeys.health,
    queryFn: fetchHealth,
    refetchInterval: 30000,
    retry: 1,
    ...options,
  });
}

export function useDatabaseHealthQuery(
  options?: Omit<
    UseQueryOptions<DatabaseHealthResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<DatabaseHealthResponse, ApiError>({
    queryKey: queryKeys.databaseHealth,
    queryFn: fetchDatabaseHealth,
    refetchInterval: 30000,
    retry: 1,
    ...options,
  });
}

export function useSystemInfoQuery(
  options?: Omit<
    UseQueryOptions<SystemInfoResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<SystemInfoResponse, ApiError>({
    queryKey: queryKeys.systemInfo,
    queryFn: fetchSystemInfo,
    staleTime: 60000,
    retry: 1,
    ...options,
  });
}

export function useAiStatusQuery(
  options?: Omit<
    UseQueryOptions<AIStatusResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<AIStatusResponse, ApiError>({
    queryKey: queryKeys.aiStatus,
    queryFn: fetchAiStatus,
    refetchInterval: 30000,
    retry: 1,
    ...options,
  });
}

export function useInspectionsQuery(
  params?: InspectionListParams,
  options?: Omit<
    UseQueryOptions<InspectionListResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<InspectionListResponse, ApiError>({
    queryKey: queryKeys.inspections(params),
    queryFn: () => fetchInspections(params),
    retry: 1,
    ...options,
  });
}

export function useInspectionDetailQuery(
  inspectionId: string | null,
  options?: Omit<
    UseQueryOptions<InspectionDetailResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<InspectionDetailResponse, ApiError>({
    queryKey: queryKeys.inspectionDetail(inspectionId ?? ""),
    queryFn: () => fetchInspectionDetail(inspectionId!),
    enabled: Boolean(inspectionId),
    retry: 1,
    ...options,
  });
}

export function useCreateInspectionMutation() {
  const queryClient = useQueryClient();
  return useMutation<InspectionDetailResponse, ApiError, InspectionCreateRequest>({
    mutationFn: createInspection,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inspections"] });
    },
  });
}

export function useUploadInspectionMediaMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    InspectionUploadResponse,
    ApiError,
    {
      file: File;
      metadata?: InspectionUploadMetadata;
      onProgress?: (percent: number) => void;
    }
  >({
    mutationFn: uploadInspectionMedia,
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["inspections"] });
      queryClient.invalidateQueries({
        queryKey: queryKeys.inspectionDetail(res.inspection_id),
      });
    },
  });
}

export function useCalculateEstimateMutation() {
  return useMutation<
    EstimateCalculateResponse,
    ApiError,
    EstimateCalculateRequest
  >({
    mutationFn: calculateEstimate,
  });
}

export function useChatMutation() {
  return useMutation<ChatResponse, ApiError, ChatRequest>({
    mutationFn: sendChatMessage,
  });
}

export function useProjectsQuery(page = 1, pageSize = 50) {
  return useQuery<GenericListResponse<ProjectRecord>, ApiError>({
    queryKey: queryKeys.projects(page, pageSize),
    queryFn: async () => {
      const { data } = await apiClient.get<GenericListResponse<ProjectRecord>>(
        "/projects",
        { params: { page, page_size: pageSize } }
      );
      return data;
    },
    retry: 1,
  });
}

export function useCreateProjectMutation() {
  const queryClient = useQueryClient();
  return useMutation<IDResponse, ApiError, ProjectCreateRequest>({
    mutationFn: async (payload) => {
      const { data } = await apiClient.post<IDResponse>("/projects", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

export function useRoadsQuery(page = 1, pageSize = 100) {
  return useQuery<GenericListResponse<RoadRecord>, ApiError>({
    queryKey: queryKeys.roads(page, pageSize),
    queryFn: async () => {
      const { data } = await apiClient.get<GenericListResponse<RoadRecord>>(
        "/roads",
        { params: { page, page_size: pageSize } }
      );
      return data;
    },
    retry: 1,
  });
}

export function useCreateRoadMutation() {
  const queryClient = useQueryClient();
  return useMutation<IDResponse, ApiError, RoadCreateRequest>({
    mutationFn: async (payload) => {
      const { data } = await apiClient.post<IDResponse>("/roads", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roads"] });
    },
  });
}

export function usePotholesQuery(params?: {
  page?: number;
  page_size?: number;
  severity?: string;
}) {
  return useQuery<GenericListResponse<PotholeRecord>, ApiError>({
    queryKey: queryKeys.potholes(params),
    queryFn: async () => {
      const { data } = await apiClient.get<GenericListResponse<PotholeRecord>>(
        "/potholes",
        { params: { page: params?.page ?? 1, page_size: params?.page_size ?? 100, severity: params?.severity } }
      );
      return data;
    },
    retry: 1,
  });
}

export function useCreatePotholeMutation() {
  const queryClient = useQueryClient();
  return useMutation<IDResponse, ApiError, PotholeCreateRequest>({
    mutationFn: async (payload) => {
      const { data } = await apiClient.post<IDResponse>("/potholes", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
      queryClient.invalidateQueries({ queryKey: ["inspections"] });
    },
  });
}

export function useMeasurementsQuery(params?: {
  page?: number;
  page_size?: number;
  pothole_id?: string;
}) {
  return useQuery<GenericListResponse<MeasurementRecord>, ApiError>({
    queryKey: queryKeys.measurements(params),
    queryFn: async () => {
      const { data } = await apiClient.get<
        GenericListResponse<MeasurementRecord>
      >("/measurements", {
        params: {
          page: params?.page ?? 1,
          page_size: params?.page_size ?? 100,
          pothole_id: params?.pothole_id,
        },
      });
      return data;
    },
    retry: 1,
  });
}

export function useCreateMeasurementMutation() {
  const queryClient = useQueryClient();
  return useMutation<IDResponse, ApiError, MeasurementCreateRequest>({
    mutationFn: async (payload) => {
      const { data } = await apiClient.post<IDResponse>("/measurements", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["measurements"] });
    },
  });
}

export function useReportsQuery(page = 1, pageSize = 50) {
  return useQuery<GenericListResponse<ReportRecord>, ApiError>({
    queryKey: queryKeys.reports(page, pageSize),
    queryFn: async () => {
      const { data } = await apiClient.get<GenericListResponse<ReportRecord>>(
        "/reports",
        { params: { page, page_size: pageSize } }
      );
      return data;
    },
    retry: 1,
  });
}

export function useCreateReportMutation() {
  const queryClient = useQueryClient();
  return useMutation<IDResponse, ApiError, ReportCreateRequest>({
    mutationFn: async (payload) => {
      const { data } = await apiClient.post<IDResponse>("/reports", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });
}

export function useAnalyzePotholeMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    PotholeImageAnalysisResponse,
    ApiError,
    {
      file: File;
      roadName?: string;
      title?: string;
      materialCode?: string;
      visionModel?: string;
      currency?: string;
      notes?: string;
      surfaceCondition?: string;
      roadSurfaceType?: string;
      trafficLevel?: string;
      repairUrgency?: string;
      baseLayerDamaged?: boolean;
      geometryShapeMode?: string;
      manualLengthM?: number;
      manualWidthM?: number;
      manualDepthM?: number;
      referenceObjectLabel?: string;
      referenceRealMm?: number;
      referencePx?: number;
      potholeLengthPx?: number;
      potholeWidthPx?: number;
      latitude?: number;
      longitude?: number;
      gpsSource?: string;
      gpsAccuracyM?: number;
      projectId?: string;
      roadId?: string;
      onProgress?: (percent: number) => void;
    }
  >({
    mutationFn: async ({
      file,
      roadName,
      title,
      materialCode,
      visionModel,
      currency,
      notes,
      surfaceCondition,
      roadSurfaceType,
      trafficLevel,
      repairUrgency,
      baseLayerDamaged,
      geometryShapeMode,
      manualLengthM,
      manualWidthM,
      manualDepthM,
      referenceObjectLabel,
      referenceRealMm,
      referencePx,
      potholeLengthPx,
      potholeWidthPx,
      latitude,
      longitude,
      gpsSource,
      gpsAccuracyM,
      projectId,
      roadId,
      onProgress,
    }) => {
      const formData = new FormData();
      formData.append("file", file);
      if (roadName?.trim()) formData.append("road_name", roadName.trim());
      if (title?.trim()) formData.append("title", title.trim());
      if (projectId?.trim()) formData.append("project_id", projectId.trim());
      if (roadId?.trim()) formData.append("road_id", roadId.trim());
      if (typeof latitude === "number" && typeof longitude === "number") {
        formData.append("latitude", String(latitude));
        formData.append("longitude", String(longitude));
        if (gpsSource?.trim()) formData.append("gps_source", gpsSource.trim());
        if (typeof gpsAccuracyM === "number") {
          formData.append("gps_accuracy_m", String(gpsAccuracyM));
        }
      }
      if (materialCode?.trim()) formData.append("material_code", materialCode.trim());
      if (visionModel?.trim() && visionModel !== "auto") {
        formData.append("vision_model", visionModel.trim());
      }
      if (currency?.trim()) formData.append("currency", currency.trim());
      if (notes?.trim()) formData.append("notes", notes.trim());
      if (surfaceCondition && surfaceCondition !== "unknown") {
        formData.append("surface_condition", surfaceCondition);
      }
      if (roadSurfaceType) formData.append("road_surface_type", roadSurfaceType);
      if (trafficLevel) formData.append("traffic_level", trafficLevel);
      if (repairUrgency) formData.append("repair_urgency", repairUrgency);
      if (baseLayerDamaged !== undefined) {
        formData.append("base_layer_damaged", String(baseLayerDamaged));
      }
      if (geometryShapeMode && geometryShapeMode !== "auto") {
        formData.append("geometry_shape_mode", geometryShapeMode);
      }
      if (manualLengthM && manualWidthM && manualDepthM) {
        formData.append("manual_length_m", String(manualLengthM));
        formData.append("manual_width_m", String(manualWidthM));
        formData.append("manual_depth_m", String(manualDepthM));
      }
      if (referenceObjectLabel?.trim()) {
        formData.append("reference_object_label", referenceObjectLabel.trim());
      }
      if (referenceRealMm && referencePx && potholeLengthPx && potholeWidthPx) {
        formData.append("reference_real_mm", String(referenceRealMm));
        formData.append("reference_px", String(referencePx));
        formData.append("pothole_length_px", String(potholeLengthPx));
        formData.append("pothole_width_px", String(potholeWidthPx));
      }

      const { data } = await apiClient.post<PotholeImageAnalysisResponse>(
        "/inspections/analyze-pothole",
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" },
          timeout: 120000,
          onUploadProgress: (evt) => {
            if (onProgress && evt.total && evt.total > 0) {
              onProgress(Math.min(100, Math.round((evt.loaded / evt.total) * 100)));
            }
          },
        }
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inspections"] });
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
      queryClient.invalidateQueries({ queryKey: ["measurements"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["geospatial"] });
    },
  });
}

export function useUpdatePotholeMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    IDResponse,
    ApiError,
    { potholeId: string; payload: PotholeUpdateRequest }
  >({
    mutationFn: async ({ potholeId, payload }) => {
      const { data } = await apiClient.patch<IDResponse>(
        `/potholes/${potholeId}`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
    },
  });
}

export function useDeletePotholeMutation() {
  const queryClient = useQueryClient();
  return useMutation<void, ApiError, string>({
    mutationFn: async (potholeId) => {
      await apiClient.delete(`/potholes/${potholeId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
    },
  });
}

export function useVerifyPotholeMeasurementMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    PotholeRecord,
    ApiError,
    { potholeId: string; payload: PotholeVerifyMeasurementRequest }
  >({
    mutationFn: async ({ potholeId, payload }) => {
      const { data } = await apiClient.patch<PotholeRecord>(
        `/potholes/${potholeId}/measurement`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["measurements"] });
    },
  });
}

export function useImageDetectionsQuery(
  imageId: string | null,
  options?: Omit<
    UseQueryOptions<ImageDetectionResponse, ApiError>,
    "queryKey" | "queryFn"
  >
) {
  return useQuery<ImageDetectionResponse, ApiError>({
    queryKey: queryKeys.imageDetections(imageId ?? ""),
    queryFn: () => fetchImageDetections(imageId ?? ""),
    enabled: Boolean(imageId),
    retry: 1,
    ...options,
  });
}

export function useDetectImagePotholesMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    ImageDetectionResponse,
    ApiError,
    { imageId: string; payload?: ImageDetectionRequest }
  >({
    mutationFn: triggerImageDetection,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.imageDetections(data.image_id) });
      queryClient.invalidateQueries({ queryKey: ["inspections"] });
      queryClient.invalidateQueries({ queryKey: ["potholes"] });
    },
  });
}

export function useKnowledgeDocumentsQuery(page = 1, pageSize = 50) {
  return useQuery<GenericListResponse<KnowledgeDocumentRecord>, ApiError>({
    queryKey: queryKeys.knowledgeDocuments(page, pageSize),
    queryFn: async () => {
      const { data } = await apiClient.get<
        GenericListResponse<KnowledgeDocumentRecord>
      >("/knowledge/documents", { params: { page, page_size: pageSize } });
      return data;
    },
    retry: 1,
  });
}

export function useUploadKnowledgeDocumentMutation() {
  const queryClient = useQueryClient();
  return useMutation<
    KnowledgeDocumentUploadResponse,
    ApiError,
    { file: File; title?: string; documentType?: string }
  >({
    mutationFn: async ({ file, title, documentType }) => {
      const formData = new FormData();
      formData.append("file", file);
      if (title?.trim()) formData.append("title", title.trim());
      if (documentType?.trim()) formData.append("document_type", documentType.trim());
      const { data } = await apiClient.post<KnowledgeDocumentUploadResponse>(
        "/knowledge/documents/upload",
        formData,
        { headers: { "Content-Type": "multipart/form-data" }, timeout: 60000 }
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge", "documents"] });
    },
  });
}

export function useDeleteKnowledgeDocumentMutation() {
  const queryClient = useQueryClient();
  return useMutation<void, ApiError, string>({
    mutationFn: async (docId) => {
      await apiClient.delete(`/knowledge/documents/${docId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge", "documents"] });
    },
  });
}

export function useGeospatialPotholesQuery(
  params?: GeospatialFilterParams,
  options?: Omit<UseQueryOptions<GeoPotholeListResponse, ApiError>, "queryKey" | "queryFn">
) {
  return useQuery<GeoPotholeListResponse, ApiError>({
    queryKey: queryKeys.geoPotholes(params),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoPotholeListResponse>(
        "/geospatial/potholes",
        { params }
      );
      return data;
    },
    retry: 1,
    ...options,
  });
}

export function useNearbyPotholesQuery(
  params: {
    lat: number;
    lng: number;
    radius_m?: number;
    severity?: string;
    project_id?: string;
  } | null
) {
  return useQuery<GeoPotholeListResponse, ApiError>({
    queryKey: queryKeys.geoNearby(params ?? undefined),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoPotholeListResponse>(
        "/geospatial/nearby",
        { params }
      );
      return data;
    },
    enabled: Boolean(params && Number.isFinite(params.lat) && Number.isFinite(params.lng)),
    retry: 1,
  });
}

export function useGeospatialRoadsQuery(projectId?: string) {
  return useQuery<GeoRoadListResponse, ApiError>({
    queryKey: queryKeys.geoRoads(projectId),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoRoadListResponse>("/geospatial/roads", {
        params: projectId ? { project_id: projectId, page_size: 100 } : { page_size: 100 },
      });
      return data;
    },
    retry: 1,
  });
}

export function useGeospatialHeatmapQuery(
  params?: GeospatialFilterParams,
  enabled = true
) {
  return useQuery<GeoHeatmapResponse, ApiError>({
    queryKey: queryKeys.geoHeatmap(params),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoHeatmapResponse>(
        "/geospatial/heatmap",
        { params }
      );
      return data;
    },
    enabled,
    retry: 1,
  });
}

export function useGeospatialStatisticsQuery(params?: {
  project_id?: string;
  road_id?: string;
  date_from?: string;
  date_to?: string;
}) {
  return useQuery<GeoStatisticsResponse, ApiError>({
    queryKey: queryKeys.geoStatistics(params),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoStatisticsResponse>(
        "/geospatial/statistics",
        { params }
      );
      return data;
    },
    retry: 1,
  });
}

export function useGeoInspectionHistoryQuery(
  params: { lat: number; lng: number; radius_m?: number } | null
) {
  return useQuery<GeoInspectionHistoryResponse, ApiError>({
    queryKey: queryKeys.geoHistory(params ?? undefined),
    queryFn: async () => {
      const { data } = await apiClient.get<GeoInspectionHistoryResponse>(
        "/geospatial/inspection-history",
        { params }
      );
      return data;
    },
    enabled: Boolean(params && Number.isFinite(params.lat) && Number.isFinite(params.lng)),
    retry: 1,
  });
}
