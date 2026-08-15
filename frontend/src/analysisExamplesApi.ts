import { apiRequest } from "./api";
import type { ExampleRunData, ExamplesData } from "./types";

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

function isRunMetadata(value: unknown): boolean {
  return isRecord(value) && typeof value.schema_version === "string" &&
    typeof value.generated_at === "string" &&
    (typeof value.provider === "string" || value.provider === null) &&
    (typeof value.model === "string" || value.model === null) &&
    (typeof value.prompt_version === "string" || value.prompt_version === null) &&
    (typeof value.provider_mode === "string" || value.provider_mode === null);
}

function isExampleRunData(value: unknown): value is ExampleRunData {
  return isRecord(value) && typeof value.rendered_markdown === "string" &&
    isRecord(value.json_export) && isRunMetadata(value.run_metadata) &&
    isRecord(value.analysis_trace) && isRecord(value.executive_snapshot) &&
    Array.isArray(value.evidence_audit) && Array.isArray(value.source_register) &&
    isRecord(value.example) && typeof value.example.id === "string" &&
    typeof value.example.label === "string" &&
    typeof value.example.description === "string" &&
    typeof value.example.service_path === "string";
}

export const listExamples = () => apiRequest<ExamplesData>("/api/examples");

export const runExample = (exampleId: string) =>
  apiRequest<ExampleRunData>(
    `/api/examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST" },
    isExampleRunData
  );
