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

export interface SafeAnalysisTraceMetadata {
  generated_at: string;
  provider: "mock" | "openai";
  model: string;
  prompt_version: string;
  feedback_analyzer_version: string;
  opportunity_risk_analyzer_version: string;
  recommendation_candidate_analyzer_version: string;
  executive_snapshot_analyzer_version: string;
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

export interface SavedProjectContextHandoff {
  handoffId: number;
  projectId: string;
  projectTitle: string;
  values: CustomFormValues;
  historicalReview: ProjectInputReviewMetadata | null;
}

export interface ManualIntakeFileHandoff {
  handoffId: number;
  competitorFile: File;
  feedbackFile: File;
  competitorCount: number;
  feedbackCount: number;
}

export interface CustomWorkspaceStateDescriptor {
  hasContent: boolean;
  busy: boolean;
  saveBlocking: boolean;
}

export interface CustomRequestSnapshot {
  revision: number;
  values: CustomFormValues;
  competitors: File;
  feedback: File;
}

export interface ProjectSummary {
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  run_count: number;
}

export interface ProjectListData {
  operation: "project_list";
  projects: ProjectSummary[];
}

export interface ProjectContext {
  target_market: string;
  platforms: string[];
  genre: string;
  audience: string;
  business_question: string;
}

export interface ProjectInputReference {
  reference_id: string;
  kind: "competitor_csv" | "feedback_txt" | "feedback_csv";
  display_label: string;
  last_known_safe_metadata: Record<string, string>;
}

export interface ProjectInputReviewMetadata {
  competitor_input_kind: "CSV";
  feedback_input_kind: "TXT" | "CSV";
  competitor_record_count: number;
  feedback_record_count: number;
  required_competitor_columns_present: string[];
  required_competitor_columns_missing: string[];
  competitor_source_type_status: string;
  competitor_source_label_coverage: SourceLabelCoverage;
  feedback_source_metadata_columns_present: string[];
  feedback_source_metadata_status: string;
  feedback_source_label_coverage: SourceLabelCoverage;
  supplied_project_context_fields: string[];
  missing_project_context_fields: string[];
}

export interface ProjectCreateContext {
  target_market?: string;
  platforms: string[];
  genre?: string;
  audience?: string;
  business_question?: string;
}

export interface ProjectCreateRunMetadata {
  provider_mode: "offline" | "online";
  public_json_schema_version: "3c.3";
  safe_analysis_trace: SafeAnalysisTraceMetadata;
}

export interface ProjectCreateRequest {
  capture_id: string;
  title: string;
  context: ProjectCreateContext;
  competitor_display_label: string;
  feedback_display_label: string;
  feedback_kind: "feedback_txt" | "feedback_csv";
  input_review_metadata: ProjectInputReviewMetadata;
  run_metadata: ProjectCreateRunMetadata;
}

export interface ProjectCreateData {
  operation: "project_create";
  project: ProjectSummary;
  created: boolean;
  idempotent_replay: boolean;
  retention: "metadata_only";
}

export interface ProjectRunRecord {
  run_id: string;
  created_at: string;
  provider_mode: string;
  public_json_schema_version: string;
  provider: string;
  model: string;
  prompt_version: string;
  input_review_metadata: ProjectInputReviewMetadata | null;
}

export interface ProjectDetail {
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  context: ProjectContext;
  inputs: ProjectInputReference[];
  runs: ProjectRunRecord[];
}

export interface ProjectShowData {
  operation: "project_show";
  project: ProjectDetail;
}

export interface ProjectDeleteData {
  operation: "project_delete";
  project_id: string;
  deleted: true;
  deleted_scope: "storage_owned_project_metadata_and_run_records_only";
}

export interface CustomPreviewSuccess {
  revision: number;
  snapshot: CustomRequestSnapshot;
  data: CustomPreviewData;
}
