export interface ApiWarning {
  category: string;
  message: string;
}

export interface ApiError {
  category: string;
  message: string;
  field: string | null;
}

export interface ApiEnvelope<T> {
  data: T | null;
  warnings: ApiWarning[];
  errors: ApiError[];
}

export type JsonPrimitive = string | number | boolean | null;
export type JsonValue = JsonPrimitive | JsonObject | JsonValue[];

export interface JsonObject {
  [key: string]: JsonValue;
}

export interface HealthData {
  status: string;
  runtime: string;
  capabilities: string[];
}

export interface ExampleSummary {
  id: string;
  label: string;
  description: string;
  service_path: string;
}

export interface ExamplesData {
  examples: ExampleSummary[];
}

export interface RunMetadata {
  schema_version: string;
  generated_at: string;
  provider: string | null;
  model: string | null;
  prompt_version: string | null;
  provider_mode: string | null;
}

export interface ExampleRunData {
  example: ExampleSummary;
  rendered_markdown: string;
  json_export: JsonObject;
  run_metadata: RunMetadata;
  analysis_trace: JsonObject;
  executive_snapshot: JsonObject;
  evidence_audit: JsonValue[];
  source_register: JsonValue[];
}
