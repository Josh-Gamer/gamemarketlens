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

export interface CompletedRunData {
  rendered_markdown: string;
  json_export: JsonObject;
  run_metadata: RunMetadata;
  analysis_trace: JsonObject;
  executive_snapshot: JsonObject;
  evidence_audit: JsonValue[];
  source_register: JsonValue[];
}

export interface ExampleRunData extends CompletedRunData {
  example: ExampleSummary;
}


export interface CustomRunData extends CompletedRunData {
  operation: "custom_run";
}

export interface SourceLabelCoverage {
  present_count: number;
  total_count: number;
}

export interface CustomPreviewCompetitor {
  display_label: string;
  input_kind: string;
  record_count: number;
  required_columns: {
    present: string[];
    missing: string[];
  };
  source_label_coverage: SourceLabelCoverage;
  source_metadata: {
    source_type_column_present: boolean;
    source_type_values_present: boolean;
    status: string;
  };
}

export interface CustomPreviewFeedback {
  display_label: string;
  input_kind: string;
  record_count: number;
  source_label_coverage: SourceLabelCoverage;
  source_metadata: {
    columns_recognized: string[];
    values_present: boolean;
    status: string;
  };
}

export interface CustomPreviewContextField {
  label: string;
  value: string;
  supplied: boolean;
}

export interface CustomPreviewData {
  operation: "custom_preview";
  input_review: {
    project_title: string;
    competitor: CustomPreviewCompetitor;
    feedback: CustomPreviewFeedback;
    context: {
      fields: CustomPreviewContextField[];
      supplied_fields: string[];
      missing_fields: string[];
    };
  };
  metadata: {
    upload_lifecycle: "request_scoped";
    analysis_executed: false;
    provider_called: false;
    persistence: "none";
  };
}

export interface CustomFormValues {
  title: string;
  target_market: string;
  platforms: string;
  genre: string;
  audience: string;
  business_question: string;
}

export interface CustomRequestSnapshot {
  revision: number;
  values: CustomFormValues;
  competitors: File;
  feedback: File;
}

export interface CustomPreviewSuccess {
  revision: number;
  snapshot: CustomRequestSnapshot;
  data: CustomPreviewData;
}
