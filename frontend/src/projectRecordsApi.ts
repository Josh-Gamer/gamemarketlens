import { apiRequest } from "./api";
import { isProjectDecisionContextData } from "./savedDecisionContext";
import type {
  ProjectCreateData,
  ProjectCreateRequest,
  ProjectDecisionContextData,
  ProjectDeleteData,
  ProjectListData,
  ProjectShowData
} from "./types";

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");
const hasExactKeys = (value: unknown, keys: readonly string[]): value is Record<string, unknown> =>
  isRecord(value) && Object.keys(value).length === keys.length &&
  keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
const isStringRecord = (value: unknown): value is Record<string, string> =>
  isRecord(value) && Object.values(value).every((item) => typeof item === "string");

function isCoverage(value: unknown): boolean {
  return isRecord(value) && typeof value.present_count === "number" &&
    typeof value.total_count === "number";
}

function isProjectSummary(value: unknown): boolean {
  return hasExactKeys(value, ["project_id", "title", "created_at", "updated_at", "run_count"]) &&
    typeof value.project_id === "string" && typeof value.title === "string" &&
    typeof value.created_at === "string" && typeof value.updated_at === "string" &&
    Number.isInteger(value.run_count) && (value.run_count as number) >= 0;
}

function isProjectCreateData(value: unknown): value is ProjectCreateData {
  return hasExactKeys(value, ["operation", "project", "created", "idempotent_replay", "retention"]) &&
    value.operation === "project_create" && isProjectSummary(value.project) &&
    typeof value.created === "boolean" && typeof value.idempotent_replay === "boolean" &&
    value.created !== value.idempotent_replay &&
    ["metadata_only", "decision_context_plaintext_json"].includes(String(value.retention));
}

function isProjectContext(value: unknown): boolean {
  return hasExactKeys(value, ["target_market", "platforms", "genre", "audience", "business_question"]) &&
    typeof value.target_market === "string" && isStringArray(value.platforms) &&
    typeof value.genre === "string" && typeof value.audience === "string" &&
    typeof value.business_question === "string";
}

function isProjectInput(value: unknown): boolean {
  return hasExactKeys(value, ["reference_id", "kind", "display_label", "last_known_safe_metadata"]) &&
    typeof value.reference_id === "string" &&
    ["competitor_csv", "feedback_txt", "feedback_csv"].includes(String(value.kind)) &&
    typeof value.display_label === "string" && isStringRecord(value.last_known_safe_metadata);
}

function isProjectReview(value: unknown): boolean {
  if (!hasExactKeys(value, [
    "competitor_input_kind", "feedback_input_kind", "competitor_record_count", "feedback_record_count",
    "required_competitor_columns_present", "required_competitor_columns_missing", "competitor_source_type_status",
    "competitor_source_label_coverage", "feedback_source_metadata_columns_present", "feedback_source_metadata_status",
    "feedback_source_label_coverage", "supplied_project_context_fields", "missing_project_context_fields"
  ])) return false;
  return value.competitor_input_kind === "CSV" && ["TXT", "CSV"].includes(String(value.feedback_input_kind)) &&
    Number.isInteger(value.competitor_record_count) && Number.isInteger(value.feedback_record_count) &&
    isStringArray(value.required_competitor_columns_present) && isStringArray(value.required_competitor_columns_missing) &&
    typeof value.competitor_source_type_status === "string" && isCoverage(value.competitor_source_label_coverage) &&
    isStringArray(value.feedback_source_metadata_columns_present) &&
    typeof value.feedback_source_metadata_status === "string" &&
    isCoverage(value.feedback_source_label_coverage) && isStringArray(value.supplied_project_context_fields) &&
    isStringArray(value.missing_project_context_fields);
}

function isProjectRun(value: unknown): boolean {
  return hasExactKeys(value, [
    "run_id", "created_at", "provider_mode", "public_json_schema_version", "provider", "model",
    "prompt_version", "input_review_metadata", "decision_continuity_available"
  ]) && typeof value.run_id === "string" && typeof value.created_at === "string" &&
    typeof value.provider_mode === "string" && typeof value.public_json_schema_version === "string" &&
    typeof value.provider === "string" && typeof value.model === "string" &&
    typeof value.prompt_version === "string" && typeof value.decision_continuity_available === "boolean" &&
    (value.input_review_metadata === null || isProjectReview(value.input_review_metadata));
}

function isProjectListData(value: unknown): value is ProjectListData {
  return hasExactKeys(value, ["operation", "projects"]) && value.operation === "project_list" &&
    Array.isArray(value.projects) && value.projects.every(isProjectSummary);
}

function isProjectShowData(value: unknown): value is ProjectShowData {
  if (!hasExactKeys(value, ["operation", "project"]) || value.operation !== "project_show" ||
      !hasExactKeys(value.project, ["project_id", "title", "created_at", "updated_at", "context", "inputs", "runs"])) return false;
  const project = value.project;
  return typeof project.project_id === "string" && typeof project.title === "string" &&
    typeof project.created_at === "string" && typeof project.updated_at === "string" &&
    isProjectContext(project.context) && Array.isArray(project.inputs) && project.inputs.every(isProjectInput) &&
    Array.isArray(project.runs) && project.runs.every(isProjectRun);
}

function isProjectDeleteData(value: unknown): value is ProjectDeleteData {
  return hasExactKeys(value, ["operation", "project_id", "deleted", "deleted_scope"]) &&
    value.operation === "project_delete" && typeof value.project_id === "string" && value.deleted === true &&
    value.deleted_scope === "storage_owned_project_run_and_decision_context_records";
}

export function createProjectMetadata(request: ProjectCreateRequest, signal?: AbortSignal) {
  return apiRequest<ProjectCreateData>("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal
  }, isProjectCreateData);
}

export function listProjects(signal?: AbortSignal) {
  return apiRequest<ProjectListData>("/api/projects", { signal }, isProjectListData);
}

export function showProject(projectId: string, signal?: AbortSignal) {
  return apiRequest<ProjectShowData>(
    `/api/projects/${encodeURIComponent(projectId)}`,
    { signal },
    isProjectShowData
  );
}

export function showProjectDecisionContext(projectId: string, runId: string, signal?: AbortSignal) {
  return apiRequest<ProjectDecisionContextData>(
    `/api/projects/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/decision-context`,
    { signal },
    isProjectDecisionContextData
  );
}

export function deleteProject(projectId: string, signal?: AbortSignal) {
  return apiRequest<ProjectDeleteData>(
    `/api/projects/${encodeURIComponent(projectId)}`,
    { method: "DELETE", signal },
    isProjectDeleteData
  );
}
