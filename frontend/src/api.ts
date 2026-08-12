import type {
  ApiEnvelope, ApiError, ApiWarning, CustomPreviewData, CustomRequestSnapshot,
  CustomRunData, ExampleRunData, ExamplesData, HealthData, ProjectCreateData,
  ProjectCreateRequest, ProjectDecisionContextData, ProjectDeleteData,
  ProjectListData, ProjectShowData, SafeAnalysisTraceMetadata,
  SteamNewsCandidateFetchData
} from "./types";
import {
  isAutomaticResearchReportRunData,
  isResearchReportExamplesData,
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData,
  isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSelectedWikidataAutomaticResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  isSteamBrowserHandoffCancelData,
  isSteamBrowserHandoffPairingData,
  isSteamPlayerFeedbackBrowserHandoffCancelData,
  isSteamPlayerFeedbackBrowserHandoffPairingData,
  type AutomaticResearchReportRunData,
  type ResearchReportExampleSummary,
  type ResearchReportExamplesData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbAutomaticResearchReportRunData,
  type SelectedIgdbWikidataAutomaticReportResearchObject,
  type SelectedIgdbWikidataAutomaticResearchReportRunData,
  type SelectedIgdbSteamAutomaticReportResearchObject,
  type SelectedIgdbSteamAutomaticResearchReportRunData,
  type SelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  type SelectedWikidataAutomaticReportResearchObject,
  type SelectedWikidataAutomaticResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
  type SelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  type SteamBrowserHandoffCancelData,
  type SteamBrowserHandoffPairingData,
  type SteamPlayerFeedbackBrowserHandoffCancelData,
  type SteamPlayerFeedbackBrowserHandoffPairingData
} from "./automaticResearchReport";
import {
  isGameIdentityResolveData,
  type GameIdentityResolveData,
  type GameIdentityResolveRequest
} from "./gameIdentity";
import {
  GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES,
  GAME_IDENTITY_MATCH_PATH,
  isGameIdentityMatchResolveData,
  type GameIdentityMatchResolveData,
  type GameIdentityMatchResolveRequest
} from "./gameIdentityMatches";
import { isProjectDecisionContextData } from "./savedDecisionContext";
import {
  isWikidataIdentityResolveData,
  type WikidataIdentityRequest,
  type WikidataIdentityResolveData
} from "./wikidataIdentity";
import { isSteamNewsCandidateFetchData } from "./steamNewsSourceCandidates";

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
function hasExactKeys(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
  return isRecord(value) && Object.keys(value).length === keys.length &&
    keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}
function isSafeAnalysisTrace(value: unknown): value is SafeAnalysisTraceMetadata {
  return hasExactKeys(value, [
    "generated_at", "provider", "model", "prompt_version", "feedback_analyzer_version",
    "opportunity_risk_analyzer_version", "recommendation_candidate_analyzer_version",
    "executive_snapshot_analyzer_version"
  ]) && typeof value.generated_at === "string" && ["mock", "openai"].includes(String(value.provider)) &&
    typeof value.model === "string" && typeof value.prompt_version === "string" &&
    typeof value.feedback_analyzer_version === "string" &&
    typeof value.opportunity_risk_analyzer_version === "string" &&
    typeof value.recommendation_candidate_analyzer_version === "string" &&
    typeof value.executive_snapshot_analyzer_version === "string";
}
function isStringRecord(value: unknown): value is Record<string, string> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "string");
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
    isStringArray(value.feedback_source_metadata_columns_present) && typeof value.feedback_source_metadata_status === "string" &&
    isCoverage(value.feedback_source_label_coverage) && isStringArray(value.supplied_project_context_fields) &&
    isStringArray(value.missing_project_context_fields);
}
function isProjectRun(value: unknown): boolean {
  return hasExactKeys(value, [
    "run_id", "created_at", "provider_mode", "public_json_schema_version", "provider", "model",
    "prompt_version", "input_review_metadata", "decision_continuity_available"
  ]) && typeof value.run_id === "string" && typeof value.created_at === "string" &&
    typeof value.provider_mode === "string" && typeof value.public_json_schema_version === "string" &&
    typeof value.provider === "string" && typeof value.model === "string" && typeof value.prompt_version === "string" &&
    typeof value.decision_continuity_available === "boolean" &&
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
export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException ? error.name === "AbortError" :
    isRecord(error) && error.name === "AbortError";
}
export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
  guard?: (data: unknown) => data is T,
  requireOkForData = false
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
    if (isEnvelope(payload, guard) &&
        (!requireOkForData || response.ok || payload.data === null)) return payload;
    return clientError("invalid_backend_response", response.ok
      ? "The local backend returned an unreadable response."
      : "The local backend returned an unreadable error response.");
  } catch (error) {
    if (isAbortError(error)) throw error;
    return clientError("network_error", "The local backend is unavailable. Start the local backend and try again.");
  }
}
export const getHealth = () => apiRequest<HealthData>("/api/health");
export function fetchSteamNewsCandidates(appIds: number[], signal?: AbortSignal) {
  return apiRequest<SteamNewsCandidateFetchData>(
    "/api/source-candidates/steam-news/fetch",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ app_ids: appIds }),
      signal
    },
    isSteamNewsCandidateFetchData
  );
}
export function resolveGameIdentity(
  request: GameIdentityResolveRequest,
  signal?: AbortSignal
) {
  return apiRequest<GameIdentityResolveData>(
    "/api/game-identities/resolve",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal
    },
    (data): data is GameIdentityResolveData =>
      isGameIdentityResolveData(data, request),
    true
  );
}
export function resolveWikidataIdentity(
  request: WikidataIdentityRequest,
  signal?: AbortSignal
) {
  return apiRequest<WikidataIdentityResolveData>(
    "/api/game-identities/wikidata/resolve",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal
    },
    (data): data is WikidataIdentityResolveData =>
      isWikidataIdentityResolveData(data, request),
    true
  );
}
export async function resolveGameIdentityMatches(
  request: GameIdentityMatchResolveRequest,
  signal?: AbortSignal
): Promise<ApiEnvelope<GameIdentityMatchResolveData>> {
  try {
    const response = await fetch(buildUrl(GAME_IDENTITY_MATCH_PATH), {
      method: "POST",
      headers: {
        "Accept": "application/json",
        "Content-Type": "application/json"
      },
      body: JSON.stringify(request),
      signal
    });
    const raw = await response.text();
    if (new TextEncoder().encode(raw).byteLength >
        GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES) {
      return clientError(
        "invalid_backend_response",
        "The local backend returned an oversized identity-match response."
      );
    }
    let payload: unknown;
    try {
      payload = JSON.parse(raw) as unknown;
    } catch {
      payload = null;
    }
    const envelopePayload = isRecord(payload) ? payload : null;
    const exactEnvelope = envelopePayload !== null &&
      Object.keys(envelopePayload).length === 3 &&
      ["data", "warnings", "errors"].every((key) =>
        Object.prototype.hasOwnProperty.call(envelopePayload, key)) &&
      (envelopePayload.data === null ||
        isGameIdentityMatchResolveData(envelopePayload.data, request)) &&
      Array.isArray(envelopePayload.warnings) && envelopePayload.warnings.every((warning) =>
        isRecord(warning) && Object.keys(warning).length === 2 &&
        Object.keys(warning).every((key) => key === "category" || key === "message") &&
        isWarning(warning)) &&
      Array.isArray(envelopePayload.errors) && envelopePayload.errors.every((error) =>
        isRecord(error) && Object.keys(error).length === 3 &&
        Object.keys(error).every((key) =>
          key === "category" || key === "message" || key === "field") &&
        isError(error));
    if (exactEnvelope && (response.ok || envelopePayload.data === null)) {
      return envelopePayload as unknown as ApiEnvelope<GameIdentityMatchResolveData>;
    }
    return clientError(
      "invalid_backend_response",
      response.ok
        ? "The local backend returned an unreadable identity-match response."
        : "The local backend returned an unreadable identity-match error response."
    );
  } catch (error) {
    if (isAbortError(error)) throw error;
    return clientError(
      "network_error",
      "The local backend is unavailable. Start the local backend and try again."
    );
  }
}
export const listExamples = () => apiRequest<ExamplesData>("/api/examples");
export const runExample = (exampleId: string) =>
  apiRequest<ExampleRunData>(`/api/examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST" }, isExampleRunData);
export const listResearchReportExamples = (signal?: AbortSignal) =>
  apiRequest<ResearchReportExamplesData>(
    "/api/research-report-examples",
    { signal },
    isResearchReportExamplesData,
    true
  );
export function runResearchReportExample(
  exampleId: string,
  signal?: AbortSignal,
  expectedExample?: ResearchReportExampleSummary
) {
  return apiRequest<AutomaticResearchReportRunData>(
    `/api/research-report-examples/${encodeURIComponent(exampleId)}/run`,
    { method: "POST", signal },
    (data): data is AutomaticResearchReportRunData =>
      isAutomaticResearchReportRunData(data, expectedExample ?? exampleId),
    true
  );
}
export function runIgdbGameProfileResearchReport(
  selected: SelectedAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        igdb_id: selected.sourceGameId,
        selected_title: selected.title,
        research_object_revision: selected.selectionRevision
      }),
      signal
    },
    (data): data is SelectedIgdbAutomaticResearchReportRunData =>
      isSelectedIgdbAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runWikidataGameProfileResearchReport(
  selected: SelectedWikidataAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedWikidataAutomaticResearchReportRunData>(
    "/api/research-reports/wikidata-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        wikidata_qid: selected.wikidataQid,
        selected_title: selected.selectedTitle,
        selected_match_id: selected.selectedMatchId,
        aggregation_revision: selected.aggregationRevision,
        selection_revision: selected.selectionRevision,
        requested_language: selected.requestedLanguage
      }),
      signal
    },
    (data): data is SelectedWikidataAutomaticResearchReportRunData =>
      isSelectedWikidataAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbWikidataGameProfileResearchReport(
  selected: SelectedIgdbWikidataAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbWikidataAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-wikidata-game-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        selected_match_id: selected.selectedMatchId,
        selected_title: selected.selectedTitle,
        match_classification: selected.matchClassification,
        aggregation_revision: selected.aggregationRevision,
        selection_revision: selected.selectionRevision,
        member_source_references: selected.memberSourceReferences.map((reference) => ({
          provider: reference.provider,
          record_id: reference.recordId,
          provider_record_id: reference.providerRecordId,
          selected_record_title: reference.selectedRecordTitle
        })),
        requested_language: selected.requestedLanguage
      }),
      signal
    },
    (data): data is SelectedIgdbWikidataAutomaticResearchReportRunData =>
      isSelectedIgdbWikidataAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbSteamStoreResearchReport(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamAutomaticResearchReportRunData>(
    "/api/research-reports/igdb-steam-store-profile",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        igdb_id: selected.igdbId,
        selected_title: selected.selectedTitle,
        steam_app_id: selected.steamAppId,
        steam_expected_title: selected.steamExpectedTitle,
        research_object_revision: selected.researchObjectRevision
      }),
      signal
    },
    (data): data is SelectedIgdbSteamAutomaticResearchReportRunData =>
      isSelectedIgdbSteamAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function runIgdbSteamPlayerFeedbackResearchReport(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamPlayerFeedbackResearchReportRunData>(
    "/api/research-reports/igdb-steam-store-player-feedback",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(steamBrowserResearchObject(selected)),
      signal
    },
    (data): data is SelectedIgdbSteamPlayerFeedbackResearchReportRunData =>
      isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(data, selected),
    true
  );
}

const STEAM_BROWSER_USER_PAGE_PATH =
  "/api/research-reports/igdb-steam-store-profile/user-page";

function steamBrowserResearchObject(
  selected: SelectedIgdbSteamAutomaticReportResearchObject
) {
  return {
    igdb_id: selected.igdbId,
    selected_title: selected.selectedTitle,
    steam_app_id: selected.steamAppId,
    steam_expected_title: selected.steamExpectedTitle,
    research_object_revision: selected.researchObjectRevision
  };
}

export function beginSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SteamBrowserHandoffPairingData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "begin",
        ...steamBrowserResearchObject(selected)
      }),
      signal
    },
    (data): data is SteamBrowserHandoffPairingData =>
      isSteamBrowserHandoffPairingData(data, selected),
    true
  );
}

export function submitSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  capture: { pageUrl: string; pageHtml: string },
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamBrowserAutomaticResearchReportRunData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "submit",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        capture_method: "webextension_active_tab",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        page_url: capture.pageUrl,
        page_html: capture.pageHtml
      }),
      signal
    },
    (data): data is SelectedIgdbSteamBrowserAutomaticResearchReportRunData =>
      isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(data, selected),
    true
  );
}

export function cancelSteamBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  cancelReason: "user_cancelled" | "source_age_assurance_unsupported",
  signal?: AbortSignal
) {
  return apiRequest<SteamBrowserHandoffCancelData>(
    STEAM_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "cancel",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        cancel_reason: cancelReason
      }),
      signal
    },
    (data): data is SteamBrowserHandoffCancelData =>
      cancelReason === "user_cancelled" &&
      isSteamBrowserHandoffCancelData(data, pairing.pairingId),
    true
  );
}

const STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH =
  "/api/research-reports/igdb-steam-store-player-feedback/user-page";

export function beginSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  signal?: AbortSignal
) {
  return apiRequest<SteamPlayerFeedbackBrowserHandoffPairingData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "begin",
        ...steamBrowserResearchObject(selected)
      }),
      signal
    },
    (data): data is SteamPlayerFeedbackBrowserHandoffPairingData =>
      isSteamPlayerFeedbackBrowserHandoffPairingData(data, selected),
    true
  );
}

export function submitSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  capture: { pageUrl: string; pageHtml: string },
  signal?: AbortSignal
) {
  return apiRequest<SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "submit",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        capture_method: "webextension_active_tab",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        page_url: capture.pageUrl,
        page_html: capture.pageHtml
      }),
      signal
    },
    (data): data is SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData =>
      isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(data, selected),
    true
  );
}

export function cancelSteamPlayerFeedbackBrowserPageHandoff(
  selected: SelectedIgdbSteamAutomaticReportResearchObject,
  pairing: { pairingId: string; pairingToken: string; bridgeNonce: string },
  cancelReason: "user_cancelled" | "source_age_assurance_unsupported",
  signal?: AbortSignal
) {
  return apiRequest<SteamPlayerFeedbackBrowserHandoffCancelData>(
    STEAM_PLAYER_FEEDBACK_BROWSER_USER_PAGE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        handoff_stage: "cancel",
        ...steamBrowserResearchObject(selected),
        pairing_id: pairing.pairingId,
        pairing_token: pairing.pairingToken,
        bridge_nonce: pairing.bridgeNonce,
        cancel_reason: cancelReason
      }),
      signal
    },
    (data): data is SteamPlayerFeedbackBrowserHandoffCancelData =>
      cancelReason === "user_cancelled" &&
      isSteamPlayerFeedbackBrowserHandoffCancelData(data, pairing.pairingId),
    true
  );
}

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
function safeFileLeafName(file: File): string {
  const leaf = file.name.replace(/\\/g, "/").split("/").pop() ?? "";
  return leaf.replace(/\s+/g, " ").trim() || "Selected file";
}
function optionalContext(value: string): string | undefined {
  const normalized = value.trim();
  return normalized || undefined;
}
export type ProjectCreateRequestBuildResult =
  | { request: ProjectCreateRequest; error: null }
  | { request: null; error: ApiError };

function projectCaptureContractError(): ProjectCreateRequestBuildResult {
  return {
    request: null,
    error: {
      category: "invalid_backend_response",
      message: "The completed analysis returned inconsistent metadata and cannot be saved safely.",
      field: null
    }
  };
}
export function buildProjectCreateRequest(
  captureId: string,
  snapshot: CustomRequestSnapshot,
  preview: CustomPreviewData,
  run: CustomRunData
): ProjectCreateRequestBuildResult {
  const review = preview.input_review;
  const trace = run.analysis_trace;
  const providerMode = run.run_metadata.provider_mode;
  const expectedProviderMode = trace.provider === "mock" ? "offline" : "online";
  if (review.competitor.input_kind !== "CSV" || !["TXT", "CSV"].includes(review.feedback.input_kind) ||
      !isSafeAnalysisTrace(trace) || !["offline", "online"].includes(String(providerMode)) ||
      providerMode !== expectedProviderMode || run.run_metadata.schema_version !== "3c.3" ||
      run.run_metadata.generated_at !== trace.generated_at ||
      run.run_metadata.provider !== trace.provider || run.run_metadata.model !== trace.model ||
      run.run_metadata.prompt_version !== trace.prompt_version) return projectCaptureContractError();
  const targetMarket = optionalContext(snapshot.values.target_market);
  const genre = optionalContext(snapshot.values.genre);
  const audience = optionalContext(snapshot.values.audience);
  const businessQuestion = optionalContext(snapshot.values.business_question);
  const context = {
    ...(targetMarket ? { target_market: targetMarket } : {}),
    platforms: snapshot.values.platforms.split(";").map((value) => value.trim()).filter(Boolean),
    ...(genre ? { genre } : {}),
    ...(audience ? { audience } : {}),
    ...(businessQuestion ? { business_question: businessQuestion } : {})
  };
  return {
    request: {
      capture_id: captureId,
      title: snapshot.values.title.trim(),
      context,
      competitor_display_label: safeFileLeafName(snapshot.competitors),
      feedback_display_label: safeFileLeafName(snapshot.feedback),
      feedback_kind: review.feedback.input_kind === "TXT" ? "feedback_txt" : "feedback_csv",
      input_review_metadata: {
        competitor_input_kind: "CSV",
        feedback_input_kind: review.feedback.input_kind as "TXT" | "CSV",
        competitor_record_count: review.competitor.record_count,
        feedback_record_count: review.feedback.record_count,
        required_competitor_columns_present: [...review.competitor.required_columns.present],
        required_competitor_columns_missing: [...review.competitor.required_columns.missing],
        competitor_source_type_status: review.competitor.source_metadata.source_type_values_present
          ? "values_present" : review.competitor.source_metadata.source_type_column_present
            ? "column_recognized_no_values" : "not_supplied",
        competitor_source_label_coverage: { ...review.competitor.source_label_coverage },
        feedback_source_metadata_columns_present: [...review.feedback.source_metadata.columns_recognized],
        feedback_source_metadata_status: review.feedback.input_kind === "TXT" ? "not_applicable_for_txt"
          : review.feedback.source_metadata.values_present ? "values_present"
            : review.feedback.source_metadata.columns_recognized.length > 0
              ? "columns_recognized_no_values" : "not_supplied",
        feedback_source_label_coverage: { ...review.feedback.source_label_coverage },
        supplied_project_context_fields: [...review.context.supplied_fields],
        missing_project_context_fields: [...review.context.missing_fields]
      },
      run_metadata: {
        provider_mode: providerMode as "offline" | "online",
        public_json_schema_version: "3c.3",
        safe_analysis_trace: { ...trace }
      }
    },
    error: null
  };
}
export function previewCustom(snapshot: CustomRequestSnapshot, signal?: AbortSignal) {
  return apiRequest<CustomPreviewData>("/api/custom/preview",
    { method: "POST", body: buildCustomFormData(snapshot), signal }, isCustomPreviewData);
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
  return apiRequest<ProjectShowData>(`/api/projects/${encodeURIComponent(projectId)}`,
    { signal }, isProjectShowData);
}
export function showProjectDecisionContext(
  projectId: string,
  runId: string,
  signal?: AbortSignal
) {
  return apiRequest<ProjectDecisionContextData>(
    `/api/projects/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/decision-context`,
    { signal },
    isProjectDecisionContextData
  );
}
export function deleteProject(projectId: string, signal?: AbortSignal) {
  return apiRequest<ProjectDeleteData>(`/api/projects/${encodeURIComponent(projectId)}`,
    { method: "DELETE", signal }, isProjectDeleteData);
}
export function runCustom(snapshot: CustomRequestSnapshot, signal?: AbortSignal) {
  return apiRequest<CustomRunData>("/api/custom/run",
    { method: "POST", body: buildCustomFormData(snapshot), signal }, isCustomRunData);
}
