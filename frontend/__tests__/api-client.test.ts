import "./setup";
import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { isNormalizedApiError, normalizeApiError } from "@/lib/api/client";
import type { ApiError } from "@/lib/api/types";

describe("Axios normalizeApiError", () => {
  it("normalizes FastAPI unified error envelopes preserving code, message, details, and requestId", () => {
    const headers = new AxiosHeaders();
    const axiosErr = new AxiosError(
      "Service Unavailable",
      "ERR_BAD_RESPONSE",
      undefined,
      undefined,
      {
        status: 503,
        statusText: "Service Unavailable",
        headers,
        config: { headers },
        data: {
          error: {
            code: "AI_NOT_CONFIGURED",
            message: "GEMINI_API_KEY is not configured on the backend.",
            details: { env_var: "GEMINI_API_KEY" },
            request_id: "req-abc-123",
            timestamp: "2026-12-07T13:00:00Z",
          },
        },
      }
    );

    const normalized = normalizeApiError(axiosErr);
    expect(isNormalizedApiError(normalized)).toBe(true);
    expect(normalized).toEqual({
      status: 503,
      code: "AI_NOT_CONFIGURED",
      message: "GEMINI_API_KEY is not configured on the backend.",
      details: { env_var: "GEMINI_API_KEY" },
      requestId: "req-abc-123",
      timestamp: "2026-12-07T13:00:00Z",
    });
  });

  it("normalizes network errors to BACKEND_UNREACHABLE", () => {
    const axiosErr = new AxiosError("Network Error", "ERR_NETWORK");
    const normalized = normalizeApiError(axiosErr);

    expect(normalized.status).toBe(0);
    expect(normalized.code).toBe("BACKEND_UNREACHABLE");
    expect(normalized.message).toContain("Cannot reach FastAPI backend");
    expect(normalized.details).toEqual({ originalCode: "ERR_NETWORK" });
  });

  it("normalizes non-envelope HTTP errors, already-normalized errors, and unknown values", () => {
    const headers = new AxiosHeaders();
    const rawHttpErr = new AxiosError(
      "Bad Gateway",
      "ERR_BAD_RESPONSE",
      undefined,
      undefined,
      {
        status: 502,
        statusText: "Bad Gateway",
        headers,
        config: { headers },
        data: { detail: "upstream timeout" },
      }
    );
    expect(normalizeApiError(rawHttpErr)).toEqual({
      status: 502,
      code: "HTTP_502",
      message: "Bad Gateway",
      details: { detail: "upstream timeout" },
    });

    const alreadyNormalized: ApiError = {
      status: 422,
      code: "VALIDATION_ERROR",
      message: "Invalid length",
      details: {},
    };
    expect(normalizeApiError(alreadyNormalized)).toBe(alreadyNormalized);

    expect(normalizeApiError(new Error("Client failure"))).toEqual({
      status: 0,
      code: "CLIENT_ERROR",
      message: "Client failure",
      details: {},
    });

    expect(normalizeApiError("unexpected-string")).toEqual({
      status: 0,
      code: "UNKNOWN_ERROR",
      message: "An unexpected error occurred.",
      details: {},
    });
  });
});
