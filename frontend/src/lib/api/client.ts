import axios, { AxiosError } from "axios";
import type { ApiError, ApiErrorEnvelope } from "@/lib/api/types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://localhost:8000";

export function resolveBackendMediaUrl(
  path: string | null | undefined
): string | null {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalized}`;
}

export const apiClient = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30000,
  headers: {
    Accept: "application/json",
  },
});

let authTokenGetter: (() => Promise<string | null>) | null = null;

export function setAuthTokenGetter(
  getter: (() => Promise<string | null>) | null
): void {
  authTokenGetter = getter;
}

apiClient.interceptors.request.use(async (config) => {
  if (!authTokenGetter) return config;
  try {
    const token = await authTokenGetter();
    if (token) {
      config.headers = config.headers ?? {};
      config.headers.Authorization = `Bearer ${token}`;
    }
  } catch {
    // Allow unauthenticated fallback when Clerk session token is unavailable
  }
  return config;
});

function isApiErrorEnvelope(payload: unknown): payload is ApiErrorEnvelope {
  if (!payload || typeof payload !== "object") return false;
  const maybe = payload as Partial<ApiErrorEnvelope>;
  return (
    !!maybe.error &&
    typeof maybe.error === "object" &&
    typeof maybe.error.code === "string" &&
    typeof maybe.error.message === "string"
  );
}

export function normalizeApiError(error: unknown): ApiError {
  if (isNormalizedApiError(error)) {
    return error;
  }

  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<unknown>;
    const status = axiosErr.response?.status ?? 0;
    const data = axiosErr.response?.data;

    if (isApiErrorEnvelope(data)) {
      return {
        status,
        code: data.error.code,
        message: data.error.message,
        details: data.error.details ?? {},
        requestId: data.error.request_id,
        timestamp: data.error.timestamp,
      };
    }

    if (status === 0 || axiosErr.code === "ERR_NETWORK") {
      return {
        status: 0,
        code: "BACKEND_UNREACHABLE",
        message: `Cannot reach FastAPI backend at ${API_BASE_URL}. Verify the backend server is running.`,
        details: { originalCode: axiosErr.code ?? "ERR_NETWORK" },
      };
    }

    return {
      status,
      code: `HTTP_${status}`,
      message: axiosErr.message || "Request failed",
      details: typeof data === "object" && data !== null ? (data as Record<string, unknown>) : {},
    };
  }

  if (error instanceof Error) {
    return {
      status: 0,
      code: "CLIENT_ERROR",
      message: error.message,
      details: {},
    };
  }

  return {
    status: 0,
    code: "UNKNOWN_ERROR",
    message: "An unexpected error occurred.",
    details: {},
  };
}

export function isNormalizedApiError(value: unknown): value is ApiError {
  return (
    !!value &&
    typeof value === "object" &&
    "code" in value &&
    "message" in value &&
    "status" in value &&
    "details" in value
  );
}

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error))
);
