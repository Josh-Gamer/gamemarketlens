import type {
  ApiEnvelope,
  ApiError,
  ApiWarning,
  ExampleRunData,
  ExamplesData,
  HealthData
} from "./types";

const API_BASE = (import.meta.env.VITE_GMI_API_BASE ?? "").replace(/\/$/, "");

function buildUrl(path: string): string {
  return API_BASE ? `${API_BASE}${path}` : path;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isWarning(value: unknown): value is ApiWarning {
  return (
    isRecord(value) &&
    typeof value.category === "string" &&
    typeof value.message === "string"
  );
}

function isError(value: unknown): value is ApiError {
  return (
    isRecord(value) &&
    typeof value.category === "string" &&
    typeof value.message === "string" &&
    (typeof value.field === "string" || value.field === null)
  );
}

function isEnvelope<T>(value: unknown): value is ApiEnvelope<T> {
  return (
    isRecord(value) &&
    "data" in value &&
    Array.isArray(value.warnings) &&
    value.warnings.every(isWarning) &&
    Array.isArray(value.errors) &&
    value.errors.every(isError)
  );
}

function clientError(category: string, message: string): ApiEnvelope<never> {
  return {
    data: null,
    warnings: [],
    errors: [{ category, message, field: null }]
  };
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit
): Promise<ApiEnvelope<T>> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");

  try {
    const response = await fetch(buildUrl(path), { ...init, headers });
    const payload: unknown = await response.json().catch(() => null);

    if (isEnvelope<T>(payload)) {
      return payload;
    }

    return clientError(
      "invalid_backend_response",
      response.ok
        ? "The local backend returned an unreadable response."
        : "The local backend returned an unreadable error response."
    );
  } catch {
    return clientError(
      "network_error",
      "The local backend is unavailable. Start the local backend and try again."
    );
  }
}

export function getHealth(): Promise<ApiEnvelope<HealthData>> {
  return apiRequest<HealthData>("/api/health");
}

export function listExamples(): Promise<ApiEnvelope<ExamplesData>> {
  return apiRequest<ExamplesData>("/api/examples");
}

export function runExample(
  exampleId: string
): Promise<ApiEnvelope<ExampleRunData>> {
  return apiRequest<ExampleRunData>(
    `/api/examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST" }
  );
}
