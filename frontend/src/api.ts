import type {
  ApiEnvelope, ApiError, ApiWarning, CustomPreviewData, CustomRequestSnapshot,
  CustomRunData, ExampleRunData, ExamplesData, HealthData
} from "./types";

const API_BASE = (import.meta.env.VITE_GMI_API_BASE ?? "").replace(/\/$/, "");
const buildUrl = (path: string) => API_BASE ? `${API_BASE}${path}` : path;
const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");
const isWarning = (value: unknown): value is ApiWarning =>
  isRecord(value) && typeof value.category === "string" && typeof value.message === "string";
const isError = (value: unknown): value is ApiError =>
  isRecord(value) && typeof value.category === "string" && typeof value.message === "string" &&
  (typeof value.field === "string" || value.field === null);
function isEnvelope<T>(value: unknown, guard?: (data: unknown) => data is T): value is ApiEnvelope<T> {
  return isRecord(value) && "data" in value &&
    (value.data === null || !guard || guard(value.data)) &&
    Array.isArray(value.warnings) && value.warnings.every(isWarning) &&
    Array.isArray(value.errors) && value.errors.every(isError);
}
function clientError(category: "network_error" | "invalid_backend_response", message: string): ApiEnvelope<never> {
  return { data: null, warnings: [], errors: [{ category, message, field: null }] };
}
function isRunMetadata(value: unknown): boolean {
  return isRecord(value) && typeof value.schema_version === "string" &&
    typeof value.generated_at === "string" &&
    (typeof value.provider === "string" || value.provider === null) &&
    (typeof value.model === "string" || value.model === null) &&
    (typeof value.prompt_version === "string" || value.prompt_version === null) &&
    (typeof value.provider_mode === "string" || value.provider_mode === null);
}
function isCompletedRun(value: unknown): boolean {
  return isRecord(value) && typeof value.rendered_markdown === "string" &&
    isRecord(value.json_export) && isRunMetadata(value.run_metadata) &&
    isRecord(value.analysis_trace) && isRecord(value.executive_snapshot) &&
    Array.isArray(value.evidence_audit) && Array.isArray(value.source_register);
}
function isExampleRunData(value: unknown): value is ExampleRunData {
  return isCompletedRun(value) && isRecord(value) && isRecord(value.example) &&
    typeof value.example.id === "string" && typeof value.example.label === "string" &&
    typeof value.example.description === "string" && typeof value.example.service_path === "string";
}
function isCustomRunData(value: unknown): value is CustomRunData {
  return isCompletedRun(value) && isRecord(value) && value.operation === "custom_run";
}
function isCoverage(value: unknown): boolean {
  return isRecord(value) && typeof value.present_count === "number" && typeof value.total_count === "number";
}
function isCustomPreviewData(value: unknown): value is CustomPreviewData {
  if (!isRecord(value) || value.operation !== "custom_preview" || !isRecord(value.input_review) ||
      !isRecord(value.metadata)) return false;
  const review = value.input_review;
  if (typeof review.project_title !== "string" || !isRecord(review.competitor) ||
      !isRecord(review.feedback) || !isRecord(review.context)) return false;
  const competitor = review.competitor;
  const feedback = review.feedback;
  return typeof competitor.display_label === "string" && typeof competitor.input_kind === "string" &&
    typeof competitor.record_count === "number" && isRecord(competitor.required_columns) &&
    isStringArray(competitor.required_columns.present) && isStringArray(competitor.required_columns.missing) &&
    isCoverage(competitor.source_label_coverage) && isRecord(competitor.source_metadata) &&
    typeof competitor.source_metadata.source_type_column_present === "boolean" &&
    typeof competitor.source_metadata.source_type_values_present === "boolean" &&
    typeof competitor.source_metadata.status === "string" &&
    typeof feedback.display_label === "string" && typeof feedback.input_kind === "string" &&
    typeof feedback.record_count === "number" && isCoverage(feedback.source_label_coverage) &&
    isRecord(feedback.source_metadata) && isStringArray(feedback.source_metadata.columns_recognized) &&
    typeof feedback.source_metadata.values_present === "boolean" &&
    typeof feedback.source_metadata.status === "string" &&
    Array.isArray(review.context.fields) && review.context.fields.every((field) =>
      isRecord(field) && typeof field.label === "string" && typeof field.value === "string" &&
      typeof field.supplied === "boolean") &&
    isStringArray(review.context.supplied_fields) && isStringArray(review.context.missing_fields) &&
    value.metadata.upload_lifecycle === "request_scoped" &&
    value.metadata.analysis_executed === false && value.metadata.provider_called === false &&
    value.metadata.persistence === "none";
}
export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException ? error.name === "AbortError" :
    isRecord(error) && error.name === "AbortError";
}
export async function apiRequest<T>(
  path: string, init?: RequestInit, guard?: (data: unknown) => data is T
): Promise<ApiEnvelope<T>> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  try {
    const response = await fetch(buildUrl(path), { ...init, headers });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch (error) {
      if (isAbortError(error)) throw error;
      payload = null;
    }
    if (isEnvelope(payload, guard)) return payload;
    return clientError("invalid_backend_response", response.ok
      ? "The local backend returned an unreadable response."
      : "The local backend returned an unreadable error response.");
  } catch (error) {
    if (isAbortError(error)) throw error;
    return clientError("network_error", "The local backend is unavailable. Start the local backend and try again.");
  }
}
export const getHealth = () => apiRequest<HealthData>("/api/health");
export const listExamples = () => apiRequest<ExamplesData>("/api/examples");
export const runExample = (exampleId: string) =>
  apiRequest<ExampleRunData>(`/api/examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST" }, isExampleRunData);
export function buildCustomFormData(snapshot: CustomRequestSnapshot): FormData {
  const form = new FormData();
  form.append("title", snapshot.values.title);
  form.append("competitors", snapshot.competitors);
  form.append("feedback", snapshot.feedback);
  const optional = ["target_market", "platforms", "genre", "audience", "business_question"] as const;
  for (const field of optional) {
    if (snapshot.values[field].trim()) form.append(field, snapshot.values[field]);
  }
  return form;
}
export function previewCustom(snapshot: CustomRequestSnapshot, signal?: AbortSignal) {
  return apiRequest<CustomPreviewData>("/api/custom/preview",
    { method: "POST", body: buildCustomFormData(snapshot), signal }, isCustomPreviewData);
}
export function runCustom(snapshot: CustomRequestSnapshot, signal?: AbortSignal) {
  return apiRequest<CustomRunData>("/api/custom/run",
    { method: "POST", body: buildCustomFormData(snapshot), signal }, isCustomRunData);
}
