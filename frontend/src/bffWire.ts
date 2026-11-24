/** G18A-E wire projections. These are separate from filesystem ApiEnvelope types. */
import { AUTOMATIC_REPORT_OPERATION_FAMILY, type AutomaticReportFamily,
  type AutomaticReportHistoryOperation, type PublishedAutomaticReportJson } from "./automaticReportHistory";
import { isPublishedAutomaticReportJson } from "./automaticResearchReport";
import { isJointReport, type JointReportExport } from "./jointReport";

export type ProtectedReportFamily = AutomaticReportFamily | "joint_game_evidence";
export type ProtectedReportOperation = AutomaticReportHistoryOperation | "research_report_joint_game_evidence_run";
const PROTECTED_OPERATION_FAMILY: Readonly<Record<ProtectedReportOperation, ProtectedReportFamily>> = {
  ...AUTOMATIC_REPORT_OPERATION_FAMILY,
  research_report_joint_game_evidence_run: "joint_game_evidence"
};

export type Guard<T> = (value: unknown) => value is T;
export function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function keys(value: unknown, expected: readonly string[]): value is Record<string, unknown> {
  return record(value) && Object.keys(value).length === expected.length &&
    expected.every((key) => Object.hasOwn(value, key));
}
export const uuid = (value: unknown): value is string => typeof value === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
export const reportId = (value: unknown): value is string => typeof value === "string" &&
  /^report-[0-9a-f]{12}$/.test(value);
export const csrfToken = (value: unknown): value is string => typeof value === "string" &&
  /^c1\.[A-Za-z0-9_-]{1,16}\.[A-Za-z0-9_-]{43}$/.test(value);

/** Preserve PostgreSQL microsecond ordering, including sub-millisecond ties. */
export function instant(value: unknown): bigint | null {
  if (typeof value !== "string") return null;
  const match = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,6}))?(Z|[+-]\d{2}:\d{2})$/.exec(value);
  if (!match) return null;
  const millis = Date.parse(match[1] + match[3]);
  if (!Number.isFinite(millis)) return null;
  // Date.parse normalizes invalid calendar days; require a real calendar date.
  const date = match[1].slice(0, 10);
  if (new Date(Date.parse(date + "T00:00:00Z")).toISOString().slice(0, 10) !== date) return null;
  return BigInt(millis) * 1000n + BigInt((match[2] ?? "").padEnd(6, "0"));
}
export const utc = (value: unknown): value is string => typeof value === "string" &&
  /(?:Z|\+00:00)$/.test(value) && instant(value) !== null;

export interface SessionSummary {
  session_id: string;
  created_at: string;
  last_seen_at: string;
  idle_expires_at: string;
  absolute_expires_at: string;
}
export interface InventorySummary extends SessionSummary {
  browser_family: "chrome" | "edge" | "firefox" | "safari" | "other" | null;
  operating_system_family: "windows" | "macos" | "linux" | "ios" | "android" | "other" | null;
  is_current: boolean;
}
export type SessionPolicy = "r5-fresh-auth-300-v1" | "r5-research-idle1800-absolute14400-v2" |
  "r5-research-idle3600-absolute14400-v3" | "r5-device-absolute604800-v4";
export function isResearchSessionPolicy(value: unknown): boolean {
  return value === "r5-research-idle1800-absolute14400-v2" || value === "r5-research-idle3600-absolute14400-v3" ||
    value === "r5-device-absolute604800-v4";
}
export type SessionData =
  | { authenticated: false; session: null; csrf_token: null }
  | { authenticated: true; session: SessionSummary; csrf_token: string;
      session_policy?: SessionPolicy;
      revocation_intents_enabled?: boolean; account_email?: string | null };
export type AuthenticatedSession = Extract<SessionData, { authenticated: true }>;
export interface InventoryData { sessions: InventorySummary[] }
export interface CompletedData {
  outcome: "completed";
  operation: "logout" | "revoke_other" | "revoke_all";
}
export interface AuthorizationData { outcome: "authorization_started"; authorization_url: string }
const SESSION_KEYS = ["session_id", "created_at", "last_seen_at", "idle_expires_at", "absolute_expires_at"];
function summaryFields(value: Record<string, unknown>): boolean {
  if (!uuid(value.session_id)) return false;
  const dates = [value.created_at, value.last_seen_at, value.idle_expires_at, value.absolute_expires_at].map(instant);
  const [created, seen, idle, absolute] = dates;
  return created !== null && seen !== null && idle !== null && absolute !== null &&
    created <= seen && seen < idle && idle <= absolute;
}
export const isSessionSummary: Guard<SessionSummary> = (value): value is SessionSummary =>
  keys(value, SESSION_KEYS) && summaryFields(value);
export const isSessionData: Guard<SessionData> = (value): value is SessionData => {
  const original = keys(value, ["authenticated", "session", "csrf_token"]);
  const policyKeys = ["authenticated", "session", "csrf_token", "session_policy", "revocation_intents_enabled"];
  const withEmail = keys(value, [...policyKeys, "account_email"]) &&
    (value.account_email === null || (typeof value.account_email === "string" &&
      new TextEncoder().encode(value.account_email).length <= 254 &&
      /^[^\s@]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*$/u.test(value.account_email) &&
      !/[\u0000-\u001f\u007f-\u009f]/u.test(value.account_email)));
  const versioned = (keys(value, policyKeys) || withEmail) && record(value) &&
    (value.session_policy === "r5-fresh-auth-300-v1" || isResearchSessionPolicy(value.session_policy)) &&
    typeof value.revocation_intents_enabled === "boolean";
  return (original || versioned) && record(value) &&
    (value.authenticated === false ? original && value.session === null && value.csrf_token === null :
      value.authenticated === true && isSessionSummary(value.session) && csrfToken(value.csrf_token));
};
export const isAuthenticatedSession: Guard<AuthenticatedSession> = (value): value is AuthenticatedSession =>
  isSessionData(value) && value.authenticated;
function isInventorySummary(value: unknown): value is InventorySummary {
  return keys(value, [...SESSION_KEYS, "browser_family", "operating_system_family", "is_current"]) &&
    summaryFields(value) && typeof value.is_current === "boolean" &&
    [null, "chrome", "edge", "firefox", "safari", "other"].includes(value.browser_family as string | null) &&
    [null, "windows", "macos", "linux", "ios", "android", "other"].includes(value.operating_system_family as string | null);
}
export const isInventoryData: Guard<InventoryData> = (value): value is InventoryData => {
  if (!keys(value, ["sessions"]) || !Array.isArray(value.sessions) ||
      value.sessions.length < 1 || value.sessions.length > 10 || !value.sessions.every(isInventorySummary)) return false;
  const sessions = value.sessions;
  if (sessions.filter((item) => item.is_current).length !== 1 ||
      new Set(sessions.map((item) => item.session_id)).size !== sessions.length) return false;
  return sessions.every((item, index) => {
    if (index === 0) return true;
    const previous = sessions[index - 1];
    const seen = instant(previous.last_seen_at)! - instant(item.last_seen_at)!;
    const created = instant(previous.created_at)! - instant(item.created_at)!;
    return seen > 0n || (seen === 0n && (created > 0n ||
      (created === 0n && previous.session_id < item.session_id)));
  });
};
export function isCompleted(operation: CompletedData["operation"]): Guard<CompletedData> {
  return (value): value is CompletedData => keys(value, ["outcome", "operation"]) &&
    value.outcome === "completed" && value.operation === operation;
}
export const isAuthorizationData: Guard<AuthorizationData> = (value): value is AuthorizationData => {
  if (!keys(value, ["outcome", "authorization_url"]) || value.outcome !== "authorization_started" ||
      typeof value.authorization_url !== "string" || !/^[\x21-\x7e]{1,4096}$/.test(value.authorization_url)) return false;
  try {
    const url = new URL(value.authorization_url);
    return url.protocol === "https:" && Boolean(url.hostname) && !url.username && !url.password && !url.hash && Boolean(url.search);
  } catch { return false; }
};

export interface PendingSessionRevocation {
  intent_id: string;
  purpose: "revoke_other" | "revoke_all";
  target_session_id: string | null;
  expires_at: string;
  recent_authentication: boolean;
}
export interface SessionRevocationData {
  outcome: "pending" | "empty" | "cancelled";
  intent: PendingSessionRevocation | null;
}
export const isSessionRevocationData: Guard<SessionRevocationData> = (value): value is SessionRevocationData => {
  if (!keys(value, ["outcome", "intent"])) return false;
  if (value.outcome === "cancelled" || value.outcome === "empty") return value.intent === null;
  const item = value.intent;
  return value.outcome === "pending" &&
    keys(item, ["intent_id", "purpose", "target_session_id", "expires_at", "recent_authentication"]) &&
    uuid(item.intent_id) && utc(item.expires_at) && typeof item.recent_authentication === "boolean" &&
    (item.purpose === "revoke_other" ? uuid(item.target_session_id) :
      item.purpose === "revoke_all" && item.target_session_id === null);
};

export interface AuthenticationCapabilities { public_sign_up_enabled: boolean; device_login_enabled?: boolean }
export const isAuthenticationCapabilities: Guard<AuthenticationCapabilities> = (value): value is AuthenticationCapabilities =>
  (keys(value, ["public_sign_up_enabled"]) ||
    keys(value, ["public_sign_up_enabled", "device_login_enabled"]) && typeof value.device_login_enabled === "boolean") &&
  typeof value.public_sign_up_enabled === "boolean";

export const SESSION_ERRORS = [
  "invalid_request", "forbidden", "authentication_required", "reauthentication_required",
  "rate_limited", "service_unavailable", "not_found", "method_not_allowed"
] as const;
export const AUTH_ERRORS = ["invalid_request", "forbidden", "rate_limited", "service_unavailable", "not_found", "method_not_allowed"] as const;
export const HISTORY_ERRORS = ["invalid_request", "forbidden", "authentication_required", "service_unavailable",
  "report_not_found", "market_version_unavailable", "report_delete_uncertain", "report_delete_response_unavailable",
  "research_owner_risk_pending", "research_queue_full", "research_queue_duplicate",
  "research_queue_expired", "research_risk_capacity",
  "research_owner_risk_cooldown",
  "research_owner_risk_rate_limit",
  "research_risk_cooldown",
  "research_risk_budget",
  "pdf_busy", "pdf_limit", "pdf_unsupported", "pdf_unavailable", "not_found", "method_not_allowed"] as const;
export interface BffError { code: string; message?: string }
export interface BffWarning { code: string; message: string }

/** Closed messages are owned by bff_direct_research_models and G18E continuation. */
export const RESEARCH_ERROR_MESSAGES: Readonly<Record<string, readonly string[]>> = {
  invalid_request: ["The research request is invalid."],
  continuation_unavailable: ["The continuation is unavailable or stale."],
  forbidden: ["The research request was not authorized."],
  authentication_required: ["An active application session is required."],
  service_unavailable: ["The research service is unavailable."],
  source_queue_busy: ["A source lookup could not enter the bounded queue. This step sent no request. Other sources may still be available."],
  source_wait_expired: ["A source lookup could not start within the remaining time. This step sent no request. Other sources may still be available."],
  search_recovery_required: ["A source request did not finish safely. Game search requires operator recovery; repeated searches will not resolve this. Share the diagnostic ID with the site operator."],
  research_cost_unavailable: ["The service could not verify the model execution allowance. Share the diagnostic ID with the site operator. Do not repeatedly submit this request."],
  research_cost_recovery_required: ["A previous model task has unconfirmed usage and is holding the execution slot. The site operator must reconcile it before research can resume. Repeated clicks will not clear it. Share the diagnostic ID."],
  research_execution_busy: ["A model task is already using the execution slot. Wait for it to finish. If this persists, share the diagnostic ID with the site operator."],
  research_owner_risk_cooldown: ["A previous model request had an unknown outcome. New model tasks have a 60-second cooldown from local isolation, then may be submitted within the cost limits. This submission did not start a model call; no automatic retry will occur. Saved reports and PDFs remain available."],
  research_owner_risk_rate_limit: ["Three distinct model requests for this account had uncertain outcomes within one hour, triggering a 3-hour cooldown. Repeated submissions do not extend it. No model call started for this submission. Saved reports and PDFs remain available."],
  research_risk_cooldown: ["Recent uncertain model requests have temporarily reached the shared safety limit. Try again after 60 seconds. No model call started for this submission. Previous requests are not retried automatically; saved reports and PDFs remain available."],
  research_risk_budget: ["The reserved model-cost budget cannot cover this new task, including previous unconfirmed charges. This submission was rejected and is not waiting in the queue. Waiting alone does not release those funds. Ask the site operator to reconcile charges or review the budget. Saved reports and PDFs remain available."],
  research_owner_risk_pending: ["A previous model request for your account has an unknown outcome and is isolated for review. New research for this account is paused. Saved reports and PDFs remain available. Share the diagnostic ID with the site operator."],
  research_risk_capacity: ["The shared limit for unresolved model requests or reserved costs has been reached. New research is paused until the site operator reconciles the pending tasks. Saved reports and PDFs remain available."],
  research_queue_full: ["The waiting queue is full; this stage was not queued and did not start a model call. Check the research or translation status before submitting again; earlier results and charges are unchanged."],
  research_queue_duplicate: ["Your account already has a waiting research request. Keep its tab open or cancel it before submitting another."],
  research_queue_expired: ["This stage could not obtain execution capacity before its waiting deadline, or was cancelled while waiting. It did not start a model call. Check the research or translation status before submitting again; earlier results and charges are unchanged."],
  research_execution_paused: ["Model execution is paused for this service or account. Ask the site operator to review admission; repeated clicks will not enable it."],
  report_capacity_full: ["Saved reports: 5/5. Delete a saved report before creating a new one."],
  research_attempt_uncertain: ["The research attempt started, but its result or cost is uncertain. A new attempt may incur additional cost."],
  research_rate_limited: ["The local research admission limit was reached."],
  research_entry_account_busy: ["This account already has a report request in progress. Check its status in the report library before starting another."],
  research_entry_account_rate_limited: ["This account submitted three new report requests within one minute. Wait before submitting another. This submission did not start research; saved reports remain available."],
  identity_queue_full: ["Game search and identity checks are busy. The waiting queue is full; no source request or model call was started."],
  identity_queue_duplicate: ["This account already has a game search or identity check in progress. Wait for it to finish before starting another."],
  identity_queue_expired: ["The game search or identity check waited 10 seconds without a slot. No source request or model call was started; try again later."],
  source_age_gate_required: [
    "Steam requires an age-gate action. This authenticated entry does not yet support browser continuation.",
    "Steam requires an age-gate action. Explicitly begin browser continuation in this application session."
  ],
  source_identity_mismatch: ["The selected game no longer matches the source. Search and select it again."],
  selection_not_supported: ["This game type or edition is not supported by the current research scope. You can inspect the search result, but cannot generate a report for it."],
  source_timeout: ["A required source did not complete within its existing deadline."],
  source_rate_limited: ["A required source is rate limited."],
  source_unavailable: ["A required source is unavailable."],
  itad_identity_mismatch: ["The verified game mapping changed or is inconsistent."],
  opencritic_identity_mismatch: ["The selected OpenCritic game identity conflicts."],
  opencritic_unavailable: ["Professional critic evidence is unavailable."],
  opencritic_permission: ["OpenCritic did not authorize this request."],
  opencritic_rate_limited: ["OpenCritic rate limited this request. No retry occurred."],
  opencritic_timeout: ["The bounded OpenCritic request timed out."],
  opencritic_upstream: ["OpenCritic is temporarily unavailable."],
  opencritic_response_invalid: ["OpenCritic returned an unsupported response."],
  itad_unavailable: ["No valid ITAD price observations are available."],
  itad_permission: ["ITAD did not authorize this request."],
  itad_rate_limited: ["ITAD rate limited this request. No automatic retry occurred."],
  itad_timeout: ["The bounded ITAD request timed out."],
  itad_upstream: ["ITAD is temporarily unavailable."],
  itad_response_invalid: ["ITAD returned an unsupported or invalid response."],
  research_busy: ["Another request is using a required research service."],
  report_result_unavailable: ["The generated report could not be validated for publication."],
  report_publication_response_unavailable: ["Publication was attempted, but its response is unavailable. Saving is not confirmed by this response."]
};
const CAPTURE_MESSAGES: Readonly<Record<string, string>> = {
  save_unavailable: "The report was generated successfully, but saving was not confirmed.",
  commit_uncertain: "The report was generated successfully. The save commit outcome is uncertain.",
  committed_response_unavailable: "The report was generated successfully. Saving committed, but clean completion was unavailable.",
  conflict: "The report was generated successfully, but saving encountered a conflict."
};
const WARNING_MESSAGES = new Map<string, Set<string>>([
  ["partial_price_source", new Set([
    "is not configured for this session", "returned no usable price observations",
    "timed out", "rate-limited this request", "could not complete this request"
  ].map((reason) => `Partial report: ITAD ${reason}. IGDB profile evidence is included; prices are unavailable.`))],
  ["report_capacity_full", new Set(["The report was generated, but was not saved because saved report capacity is full. Completed research usage still applies. Delete a saved report before creating another report."])],
  ["identity_no_matches", new Set(["No provider-neutral game identity matches are available."])],
  ["identity_partial", new Set(["The result contains partial provider identity coverage."])],
  ["identity_provider_failure_count", new Set([1, 2].map((n) => `${n} provider identity attempt(s) failed or canceled.`))],
  ["identity_provider_unavailable_count", new Set([1, 2].map((n) => `${n} provider identity attempt(s) were unavailable.`))],
  ["cross_source_relation_unverified", new Set(["The fresh cross-source relation could not be revalidated; source-local report coverage remains explicit."])],
  ["review_fact_trust_filtering", new Set([
    "One or more model-produced player-feedback facts were excluded by deterministic trust validation. The published report contains only surviving validated facts.",
    "No model-produced player-feedback fact passed deterministic trust validation. The report was published from validated IGDB and Steam Store base facts only."
  ])],
  ...Object.entries(CAPTURE_MESSAGES).map(([code, message]): [string, Set<string>] => [code, new Set([message])])
]);
const omissions = new Set<string>();
const unavailablePairs = new Set<string>();
for (const language of ["English", "Simplified Chinese"]) for (const polarity of ["positive", "negative"]) {
  for (let n = 1; n <= 20; ++n) omissions.add(
    `The ${language} ${polarity} Steam review stratum omitted ${n} returned ${n === 1 ? "item" : "items"} because ${n === 1 ? "its" : "their"} language or recommendation polarity did not match the requested stratum. Only matching items remained eligible for projection.`
  );
  for (const reason of ["request timed out", "request did not complete safely", "upstream response was unsuccessful",
    "response did not satisfy the bounded projection contract", ...[
      "response-header requirements", "response-body limits", "JSON-envelope requirements", "review-item shape requirements",
      "review language-or-polarity requirements", "review-timestamp requirements", "review-text limits"
    ].map((label) => `did not satisfy the bounded ${label}`)]) unavailablePairs.add(
      `The ${language} Steam review pair was unavailable because its ${polarity} stratum ${reason}. The pair was omitted atomically.`
    );
}
WARNING_MESSAGES.set("steam_review_item_contract_omission", omissions);
WARNING_MESSAGES.set("steam_review_pair_unavailable", unavailablePairs);
function researchWarning(value: unknown): value is BffWarning {
  return keys(value, ["code", "message"]) && typeof value.code === "string" &&
    typeof value.message === "string" && WARNING_MESSAGES.get(value.code)?.has(value.message) === true;
}
function researchError(value: unknown): value is BffError {
  if (keys(value, ["code"])) return value.code === "not_found" || value.code === "method_not_allowed";
  return keys(value, ["code", "message"]) && typeof value.code === "string" &&
    typeof value.message === "string" && Object.hasOwn(RESEARCH_ERROR_MESSAGES, value.code) &&
    RESEARCH_ERROR_MESSAGES[value.code].includes(value.message);
}
export function researchEnvelopeGuard<T>(guard: Guard<T>): Guard<BffEnvelope<T>> {
  return (value): value is BffEnvelope<T> => keys(value, ["data", "warnings", "errors"]) &&
    Array.isArray(value.warnings) && value.warnings.length <= 16 && value.warnings.every(researchWarning) &&
    Array.isArray(value.errors) && (value.data === null
      ? value.warnings.length === 0 && value.errors.length === 1 && researchError(value.errors[0])
      : value.errors.length === 0 && guard(value.data));
}
export interface BffGeneration<T> { result: T; history_capture: HistoryCapture }
export function generationGuard<T extends { run_metadata: { report_id: string } }>(guard: Guard<T>): Guard<BffGeneration<T>> {
  return (value): value is BffGeneration<T> => keys(value, ["result", "history_capture"]) &&
    guard(value.result) && isHistoryCapture(value.history_capture) &&
    value.result.run_metadata.report_id === value.history_capture.report_id;
}
export interface BffEnvelope<T> { data: T | null; warnings: BffWarning[]; errors: BffError[] }
export function envelopeGuard<T>(guard: Guard<T>, codes: readonly string[]): Guard<BffEnvelope<T>> {
  return (value): value is BffEnvelope<T> => keys(value, ["data", "warnings", "errors"]) &&
    Array.isArray(value.warnings) && value.warnings.length === 0 && Array.isArray(value.errors) &&
    (value.data === null ? value.errors.length === 1 && keys(value.errors[0], ["code"]) &&
      typeof value.errors[0].code === "string" && codes.includes(value.errors[0].code) :
      value.errors.length === 0 && guard(value.data));
}

export const CAPTURE_STATUSES = ["saved", "save_unavailable", "commit_uncertain", "committed_response_unavailable", "conflict"] as const;
export interface HistoryCapture { status: typeof CAPTURE_STATUSES[number]; report_id: string; detail_path: string | null }
export const isHistoryCapture: Guard<HistoryCapture> = (value): value is HistoryCapture => {
  return keys(value, ["status", "report_id", "detail_path"]) && reportId(value.report_id) &&
    CAPTURE_STATUSES.some((status) => status === value.status) &&
    value.detail_path === (value.status === "saved" ? `/api/v1/reports/${value.report_id}` : null);
};

export interface BffReportSummary {
  report_id: string;
  operation: ProtectedReportOperation;
  report_family: ProtectedReportFamily;
  saved_at: string;
  generated_at: string;
  root_report_id: string;
  parent_report_id: string | null;
  generation_number: number;
  research_object_id: string;
  research_object_title: string;
}
export type BffReportRetention =
  | { policy: "per_user_five_explicit_delete"; retention_limit: 5; secure_erase_guaranteed: false }
  | { policy: "designated_test_account_explicit_delete"; retention_limit: null; secure_erase_guaranteed: false };
export interface BffReportCapacity {
  active_count: number;
  retention: BffReportRetention;
}
export interface BffReportList extends BffReportCapacity {
  reports: BffReportSummary[];
  next_cursor: string | null;
}
export interface BffReportParentSnapshot extends Omit<BffReportSummary, "parent_report_id"> { scope_sha256: string }
export interface BffReportArtifact { byte_count: number; sha256: string; download_path: string }
export interface BffReportDetail {
  summary: BffReportSummary;
  metadata_version: 1 | 2;
  lineage_version: 1 | 2;
  refinement_kind: "initial" | "rerun_same_scope";
  refinement_note: string | null;
  parent_snapshot: BffReportParentSnapshot | null;
  markdown: string;
  json_export: PublishedAutomaticReportJson | JointReportExport;
  artifacts: { markdown: BffReportArtifact; json: BffReportArtifact };
}
export interface BffReportDeleted { outcome: "completed"; operation: "delete"; report_id: string }
const SUMMARY_KEYS = ["report_id", "operation", "report_family", "saved_at", "generated_at",
  "root_report_id", "parent_report_id", "generation_number", "research_object_id", "research_object_title"];
const boundedText = (value: unknown, limit: number): value is string =>
  typeof value === "string" && value.length > 0 && Array.from(value).length <= limit;
const digest = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
export const isHistoryOperation = (value: unknown): value is ProtectedReportOperation =>
  typeof value === "string" && Object.hasOwn(PROTECTED_OPERATION_FAMILY, value);
function reportSummaryFields(value: Record<string, unknown>): boolean {
  return reportId(value.report_id) && isHistoryOperation(value.operation) &&
    value.report_family === PROTECTED_OPERATION_FAMILY[value.operation] &&
    utc(value.saved_at) && utc(value.generated_at) && reportId(value.root_report_id) &&
    Number.isInteger(value.generation_number) && Number(value.generation_number) >= 0 && Number(value.generation_number) <= 1_000_000 &&
    typeof value.research_object_id === "string" && /^game-[0-9a-f]{12}$/.test(value.research_object_id) &&
    boundedText(value.research_object_title, 200);
}
export const isBffReportSummary: Guard<BffReportSummary> = (value): value is BffReportSummary => {
  if (!keys(value, SUMMARY_KEYS) || !reportSummaryFields(value)) return false;
  return value.parent_report_id === null
    ? value.generation_number === 0 && value.root_report_id === value.report_id
    : reportId(value.parent_report_id) && Number(value.generation_number) >= 1 &&
      value.report_id !== value.parent_report_id && value.report_id !== value.root_report_id;
};
function reportCapacityFields(value: Record<string, unknown>): boolean {
  if (!Number.isSafeInteger(value.active_count) || Number(value.active_count) < 0 ||
      !keys(value.retention, ["policy", "retention_limit", "secure_erase_guaranteed"]) ||
      value.retention.secure_erase_guaranteed !== false) return false;
  return value.retention.policy === "per_user_five_explicit_delete" && value.retention.retention_limit === 5 ||
    value.retention.policy === "designated_test_account_explicit_delete" && value.retention.retention_limit === null;
}
export const isBffReportCapacity: Guard<BffReportCapacity> = (value): value is BffReportCapacity =>
  keys(value, ["active_count", "retention"]) && reportCapacityFields(value);
function reportCursorPosition(value: unknown): { savedAt: string; id: string } | null {
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]{1,80}$/.test(value)) return null;
  try {
    const raw = atob(value.replaceAll("-", "+").replaceAll("_", "/"));
    if (btoa(raw).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "") !== value) return null;
    const parts = raw.split("|");
    if (parts.length !== 3 || parts[0] !== "1" ||
        !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00$/.test(parts[1]) ||
        !utc(parts[1]) || !reportId(parts[2])) return null;
    return { savedAt: parts[1], id: parts[2] };
  } catch { return null; }
}
export const isReportCursor = (value: unknown): value is string => reportCursorPosition(value) !== null;
export const isBffReportList: Guard<BffReportList> = (value): value is BffReportList => {
  if (!keys(value, ["reports", "retention", "active_count", "next_cursor"]) ||
      !reportCapacityFields(value) || !Array.isArray(value.reports) || value.reports.length > 5 ||
      value.reports.length > Number(value.active_count) || !value.reports.every(isBffReportSummary)) return false;
  const reports = value.reports;
  if (value.next_cursor !== null) {
    const cursor = reportCursorPosition(value.next_cursor), last = reports.at(-1);
    if (!cursor || !last || reports.length !== 5 || Number(value.active_count) <= 5 ||
        cursor.id !== last.report_id || instant(cursor.savedAt) !== instant(last.saved_at)) return false;
  }
  return new Set(reports.map((item) => item.report_id)).size === reports.length && reports.every((item, index) => {
    if (index === 0) return true;
    const previous = reports[index - 1];
    const time = instant(previous.saved_at)! - instant(item.saved_at)!;
    return time > 0n || (time === 0n && previous.report_id < item.report_id);
  });
};
export function bffReportPageGuard(after?: string): Guard<BffReportList> {
  const cursor = after === undefined ? null : reportCursorPosition(after);
  return (value): value is BffReportList => {
    if (!isBffReportList(value) || after !== undefined && !cursor) return false;
    if (!cursor) return value.reports.length === Math.min(5, value.active_count) &&
      (value.next_cursor !== null) === (value.active_count > 5);
    return value.reports.every(report => {
      const time = instant(report.saved_at)! - instant(cursor.savedAt)!;
      return time < 0n || time === 0n && report.report_id > cursor.id;
    });
  };
}
function isBffReportParent(value: unknown): value is BffReportParentSnapshot {
  return keys(value, [...SUMMARY_KEYS.filter((key) => key !== "parent_report_id"), "scope_sha256"]) &&
    reportSummaryFields(value) && digest(value.scope_sha256);
}
function isBffArtifact(value: unknown, id: string, kind: "markdown" | "json"): value is BffReportArtifact {
  return keys(value, ["byte_count", "sha256", "download_path"]) && Number.isInteger(value.byte_count) &&
    Number(value.byte_count) >= 1 && Number(value.byte_count) <= 1_048_576 && digest(value.sha256) &&
    value.download_path === `/api/v1/reports/${id}/artifacts/${kind}`;
}
export function bffReportDetailGuard(expectedId: string): Guard<BffReportDetail> {
  return (value): value is BffReportDetail => {
    if (!reportId(expectedId) || !keys(value, ["summary", "metadata_version", "lineage_version", "refinement_kind",
      "refinement_note", "parent_snapshot", "markdown", "json_export", "artifacts"]) ||
        !isBffReportSummary(value.summary) || value.summary.report_id !== expectedId ||
        (value.metadata_version !== 1 && value.metadata_version !== 2) || value.lineage_version !== value.metadata_version ||
        (value.refinement_note !== null && !boundedText(value.refinement_note, 500)) || typeof value.markdown !== "string" ||
        !(isJointReport(value.json_export) || isPublishedAutomaticReportJson(value.json_export, "bff")) ||
        !keys(value.artifacts, ["markdown", "json"]) ||
        !isBffArtifact(value.artifacts.markdown, expectedId, "markdown") || !isBffArtifact(value.artifacts.json, expectedId, "json")) return false;
    const summary = value.summary;
    if (value.refinement_kind === "initial") {
      if (summary.parent_report_id !== null || value.parent_snapshot !== null) return false;
    } else if (value.refinement_kind === "rerun_same_scope") {
      if (!isBffReportParent(value.parent_snapshot) || value.parent_snapshot.report_id !== summary.parent_report_id ||
          value.parent_snapshot.root_report_id !== summary.root_report_id ||
          value.parent_snapshot.generation_number + 1 !== summary.generation_number ||
          value.parent_snapshot.operation !== summary.operation || value.parent_snapshot.report_family !== summary.report_family) return false;
    } else return false;
    const published = value.json_export;
    const joint = published.schema_version === "selected_joint_game_evidence_v1";
    if ((summary.report_family === "joint_game_evidence") !== joint ||
        (joint && (value.metadata_version !== 2 || value.lineage_version !== 2))) return false;
    if ((summary.report_family === "igdb_opencritic_critic_evidence") !==
        (published.schema_version === "selected_igdb_opencritic_critic_evidence_v1")) return false;
    if ((summary.report_family === "igdb_itad_price_snapshot") !==
        (published.schema_version === "selected_igdb_itad_price_snapshot_v1")) return false;
    const report = published.schema_version === "automatic_research_report_v1" ? published : published.report;
    return report.report_id === expectedId && instant(report.generated_at) === instant(summary.generated_at) &&
      report.research_object.research_object_id === summary.research_object_id && report.research_object.title === summary.research_object_title &&
      value.markdown === published.markdown && new TextEncoder().encode(value.markdown).length === value.artifacts.markdown.byte_count;
  };
}
export interface BffRegenerationIntent {
  operation: "research_report_regeneration_intent_create";
  regeneration_intent_id: string;
  parent_report_id: string;
  generation_operation: BffReportSummary["operation"];
  report_family: BffReportSummary["report_family"];
  execution_kind: "direct" | "browser_assisted";
  expires_at: string;
  research_object: { research_object_id: string; title: string };
}
export function bffRegenerationIntentGuard(parent: BffReportDetail): Guard<BffRegenerationIntent> {
  return (value): value is BffRegenerationIntent => parent.metadata_version === 2 && parent.lineage_version === 2 &&
    keys(value, ["operation", "regeneration_intent_id", "parent_report_id", "generation_operation",
      "report_family", "execution_kind", "expires_at", "research_object"]) &&
    value.operation === "research_report_regeneration_intent_create" &&
    typeof value.regeneration_intent_id === "string" && /^[A-Za-z0-9_-]{43}$/.test(value.regeneration_intent_id) &&
    value.parent_report_id === parent.summary.report_id && value.generation_operation === parent.summary.operation &&
    value.report_family === parent.summary.report_family &&
    value.execution_kind === (parent.summary.report_family === "igdb_steam_store_browser_profile" ||
      parent.summary.report_family === "igdb_steam_player_feedback_browser" ? "browser_assisted" : "direct") &&
    utc(value.expires_at) && Date.parse(value.expires_at) > Date.now() &&
    keys(value.research_object, ["research_object_id", "title"]) &&
    value.research_object.research_object_id === parent.summary.research_object_id &&
    value.research_object.title === parent.summary.research_object_title;
}
export function bffReportDeletedGuard(expectedId: string): Guard<BffReportDeleted> {
  return (value): value is BffReportDeleted => reportId(expectedId) && keys(value, ["outcome", "operation", "report_id"]) &&
    value.outcome === "completed" && value.operation === "delete" && value.report_id === expectedId;
}
