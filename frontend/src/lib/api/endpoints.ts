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
  HealthResponse,
  InspectionCreateRequest,
  InspectionDetailResponse,
  InspectionListParams,
  InspectionListResponse,
  InspectionUploadMetadata,
  InspectionUploadResponse,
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
