import { isItadPriceSnapshotExport, type ItadPriceSnapshotExport, type ItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import { isOpenCriticExport, type OpenCriticExport, type OpenCriticRunData } from "./opencriticEvidence";

export const AUTOMATIC_REPORT_SECTION_IDS = [
  // The narrative section contract is unchanged by the independent price appendix.
  "executive_summary",
  "game_profile",
  "product_positioning",
  "core_experience_and_differentiation",
  "strengths",
  "weaknesses_and_player_pain_points",
  "player_feedback_themes",
  "competitor_comparison",
  "recent_developments",
  "opportunities_and_risks",
  "agent_summary_and_next_checks",
  "evidence_and_limitations"
] as const;

export type AutomaticReportSectionId = typeof AUTOMATIC_REPORT_SECTION_IDS[number];
export type AutomaticReportSectionStatus =
  | "available"
  | "insufficient_evidence"
  | "not_collected"
  | "source_unavailable"
  | "conflicting_sources";
export type AutomaticReportClassification =
  | "observation"
  | "quotation_summary"
  | "analysis_inference";
export type AutomaticReportImportance = "primary" | "supporting";
export type AutomaticReportSourceFamily =
  | "identity_official_metadata"
  | "official_product_page"
  | "official_announcement"
  | "player_feedback"
  | "competitor_context"
  | "analyst_supplied";
export type AutomaticReportFactType =
  | "game_profile"
  | "product_positioning"
  | "core_experience"
  | "strength_signal"
  | "weakness_signal"
  | "player_feedback_signal"
  | "competitor_signal"
  | "recent_development"
  | "opportunity_signal"
  | "risk_signal"
  | "next_check"
  | "limitation";

export interface ResearchReportExampleSummary {
  id: string;
  label: string;
  description: string;
  disclosure: string;
}

export interface ResearchReportExamplesData {
  operation: "research_report_example_list";
  examples: ResearchReportExampleSummary[];
}

export interface AutomaticReportResearchObject {
  title: string;
  canonical_source: string;
  canonical_source_id: string;
  canonical_url: string;
  revision: number;
  research_object_id: string;
}

export interface AutomaticReportSourceRecord {
  source_id: string;
  research_object_id: string;
  research_object_revision: number;
  source_family: AutomaticReportSourceFamily;
  source_type: string;
  source_label: string;
  canonical_url: string;
  provider_source_id: string;
  retrieved_at: string;
  published_at: string | null;
  language: string | null;
  platform: string | null;
  region: string | null;
  time_scope: string | null;
  attribution: string;
  reuse_note: string;
  content_sha256: string;
  safe_excerpt: string;
  validation_outcome: "validated";
}

export interface AutomaticReportSourceReference {
  source_id: string;
  locator: string;
}

export interface AutomaticReportStructuredFact {
  fact_type: AutomaticReportFactType;
  subject: string;
  statement: string;
  classification: AutomaticReportClassification;
  source_references: AutomaticReportSourceReference[];
  conflict_group: string | null;
  limitation: string | null;
  fact_id: string;
  research_object_id: string;
  research_object_revision: number;
}

export interface AutomaticReportClaim {
  title: string;
  statement: string;
  classification: AutomaticReportClassification;
  fact_ids: string[];
  importance: AutomaticReportImportance;
  claim_id: string;
  research_object_id: string;
  research_object_revision: number;
  section_id: AutomaticReportSectionId;
}

export interface AutomaticReportSection {
  section_id: AutomaticReportSectionId;
  title: string;
  status: AutomaticReportSectionStatus;
  summary: string | null;
  limitation: string | null;
  claim_ids: string[];
}

export interface AutomaticReportAuditRow {
  claim_id: string;
  section_id: AutomaticReportSectionId;
  resolved_fact_ids: string[];
  resolved_source_ids: string[];
}

export interface AutomaticReportProviderMetadata {
  provider: "mock" | "openai";
  mode: "offline" | "online";
  extractor_model: string;
  extractor_prompt_version: string;
  synthesizer_model: string;
  synthesizer_prompt_version: string;
  provider_call_count: number;
}

export interface AutomaticResearchReportExport {
  schema_version: "automatic_research_report_v1";
  report_contract_version: "general_game_report_v1";
  report_id: string;
  research_object: AutomaticReportResearchObject;
  source_records: AutomaticReportSourceRecord[];
  structured_facts: AutomaticReportStructuredFact[];
  report_claims: AutomaticReportClaim[];
  sections: AutomaticReportSection[];
  top_finding_claim_ids: string[];
  claim_evidence_audit: AutomaticReportAuditRow[];
  provider_metadata: AutomaticReportProviderMetadata;
  generated_at: string;
  markdown: string;
}

export interface AutomaticResearchReportRunMetadata {
  schema_version: "automatic_research_report_v1";
  report_contract_version: "general_game_report_v1";
  report_id: string;
  generated_at: string;
  provider: "mock" | "openai";
  provider_mode: "offline" | "online";
  extractor_model: string;
  extractor_prompt_version: string;
  synthesizer_model: string;
  synthesizer_prompt_version: string;
  provider_call_count: number;
}

export type AutomaticReportHistoryCaptureStatus =
  | "saved"
  | "not_configured"
  | "save_failed";

export interface AutomaticResearchReportRunData {
  operation: "research_report_example_run";
  example: ResearchReportExampleSummary;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
}

export interface SelectedAutomaticReportResearchObject {
  provider: "igdb";
  sourceGameId: number;
  title: string;
  selectionRevision: number;
}

export interface SelectedIgdbResearchSource {
  provider: "igdb";
  source_game_id: number;
  title: string;
}

export interface SelectedWikidataAutomaticReportResearchObject {
  wikidataQid: string;
  selectedTitle: string;
  selectedMatchId: string;
  aggregationRevision: string;
  selectionRevision: number;
  requestedLanguage: string;
}

export interface SelectedIgdbWikidataMemberSourceReference {
  provider: "wikidata" | "igdb";
  recordId: string;
  providerRecordId: string | number;
  selectedRecordTitle: string;
}

export interface SelectedIgdbWikidataAutomaticReportResearchObject {
  selectedMatchId: string;
  selectedTitle: string;
  matchClassification: "strong_match" | "possible_match";
  aggregationRevision: string;
  selectionRevision: number;
  memberSourceReferences: [
    SelectedIgdbWikidataMemberSourceReference,
    SelectedIgdbWikidataMemberSourceReference
  ];
  requestedLanguage: string;
}

export interface SelectedWikidataResearchSource {
  provider: "wikidata";
  wikidata_qid: string;
  title: string;
  selected_match_id: string;
  aggregation_revision: string;
  selection_revision: number;
}

export interface SelectedIgdbSteamAutomaticReportResearchObject {
  igdbId: number;
  selectedTitle: string;
  steamAppId: number;
  steamExpectedTitle: string;
  researchObjectRevision: number;
}

export interface SteamStoreResearchSource {
  provider: "steam_store";
  steam_app_id: number;
  title: string;
  canonical_url: string;
}

export interface SelectedIgdbSteamResearchSources {
  igdb_game_profile: SelectedIgdbResearchSource;
  steam_store_product_page: SteamStoreResearchSource;
}

export interface SteamUserReviewsResearchSource {
  provider: "steam_user_reviews";
  steam_app_id: number;
  method: "get_list";
  endpoint: string;
  filter: "recent";
  purchase_type: "all";
  language_codes: ["english", "schinese"];
  raw_review_retained: false;
}

export interface SelectedIgdbSteamPlayerFeedbackResearchSources {
  igdb_game_profile: SelectedIgdbResearchSource;
  steam_store_product_page: SteamStoreResearchSource;
  steam_user_reviews: SteamUserReviewsResearchSource;
}

export interface SteamReviewStratumCoverage {
  source_type: string;
  polarity: "positive" | "negative";
  received_count: number;
  eligible_count: number;
  projected_count: number;
  duplicate_omitted_count: number;
  unsafe_omitted_count: number;
  short_omitted_count: number;
  overlong_omitted_count: number;
  segment_bound_omitted_count: number;
  steam_purchase_projected_count: number;
  received_for_free_projected_count: number;
  early_access_projected_count: number;
  oldest_projected_at: string | null;
  newest_projected_at: string | null;
}

export interface SteamReviewLanguagePairCoverage {
  language_code: "english" | "schinese";
  display_language: "English" | "Simplified Chinese";
  status: "collected" | "source_unavailable";
  strata: SteamReviewStratumCoverage[];
}

export interface SteamPlayerFeedbackCoverage {
  method: "steam_user_reviews_recent_bilingual_strata";
  maximum_received_count: 80;
  maximum_projected_count: 16;
  representative: false;
  prevalence_estimate: false;
  language_is_market_proxy: false;
  raw_review_retained: false;
  language_pairs: [SteamReviewLanguagePairCoverage, SteamReviewLanguagePairCoverage];
}

export interface LimitedBilingualPlayerFeedbackCoverage {
  report_label: "Limited bilingual player-feedback research report";
  source_count: 2 | 4 | 6;
  collected_dimensions: string[];
  not_collected_dimensions: [
    "competitor_context",
    "recent_official_developments",
    "commercial_market_context"
  ];
  independent_triangulation: false;
  player_feedback: SteamPlayerFeedbackCoverage;
}

export interface LimitedMultiSourceCoverage {
  report_label: "Limited multi-source research report";
  source_count: 2;
  collected_dimensions: [
    "identity_and_profile_metadata",
    "official_product_description"
  ];
  not_collected_dimensions: [
    "player_feedback",
    "competitor_context",
    "recent_official_developments",
    "commercial_market_context"
  ];
  independent_triangulation: false;
}

export interface SelectedIgdbAutomaticResearchReportRunData {
  operation: "research_report_igdb_game_profile_run";
  research_source: SelectedIgdbResearchSource;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface SelectedWikidataAutomaticResearchReportRunData {
  operation: "research_report_wikidata_game_profile_run";
  research_source: SelectedWikidataResearchSource;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface G11cSourceRevalidation {
  provider: "igdb" | "wikidata";
  status: "revalidated" | "unavailable" | "failed";
  source_error_code:
    | "identity_authentication"
    | "source_timeout"
    | "source_rate_limited"
    | "source_upstream"
    | "source_response_invalid"
    | null;
}

export interface G11cSelectionBinding {
  binding_mode: "stateless_self_consistency_and_fresh_source_revalidation";
  selected_match_id: string;
  selected_title: string;
  match_classification: "strong_match" | "possible_match";
  aggregation_revision: string;
  selection_revision: number;
  source_revalidation_status: [G11cSourceRevalidation, G11cSourceRevalidation];
  fresh_cross_source_relation: "revalidated" | "relation_unverified";
  historical_aggregation_revalidated: false;
}

export interface G11cSourceCoverageItem {
  provider: "igdb" | "wikidata";
  status: "collected" | "unavailable" | "failed";
  source_id: string | null;
  source_error_code: G11cSourceRevalidation["source_error_code"];
  explanation: string;
}

export interface G11cSourceCoverage {
  requested_source_count: 2;
  collected_source_count: 1 | 2;
  publication_mode: "combined" | "igdb_partial" | "wikidata_partial";
  independent_triangulation: false;
  sources: [G11cSourceCoverageItem, G11cSourceCoverageItem];
  limitation_codes: Array<"source_local_fact_representation_incomplete">;
}

export interface G11cConflictObservation {
  provider: "igdb" | "wikidata";
  source_id: string;
  locator: string;
  canonical_values: string[];
  language: string | null;
  precision: number[] | null;
}

export interface G11cConflictGroup {
  conflict_group_id: string;
  comparison_field: "release_date" | "platform" | "game_mode";
  status: "unresolved_difference";
  observations: [G11cConflictObservation, G11cConflictObservation];
}

export interface SelectedIgdbWikidataResearchReportJsonExport {
  schema_version: "selected_igdb_wikidata_research_report_v1";
  selection_binding: G11cSelectionBinding;
  source_coverage: G11cSourceCoverage;
  conflict_groups: G11cConflictGroup[];
  report: AutomaticResearchReportExport;
  markdown: string;
}

export interface SelectedIgdbWikidataAutomaticResearchReportRunData {
  operation: "research_report_igdb_wikidata_game_profile_run";
  rendered_markdown: string;
  json_export: SelectedIgdbWikidataResearchReportJsonExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface SelectedIgdbSteamAutomaticResearchReportRunData {
  operation: "research_report_igdb_steam_store_profile_run";
  research_sources: SelectedIgdbSteamResearchSources;
  coverage: LimitedMultiSourceCoverage;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface SelectedIgdbSteamPlayerFeedbackResearchReportRunData {
  operation: "research_report_igdb_steam_store_player_feedback_run";
  research_sources: SelectedIgdbSteamPlayerFeedbackResearchSources;
  coverage: LimitedBilingualPlayerFeedbackCoverage;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface SteamBrowserHandoffResearchObject {
  igdb_id: number;
  selected_title: string;
  steam_app_id: number;
  steam_expected_title: string;
  research_object_revision: number;
}

export interface SteamBrowserHandoffPairingData {
  operation: "research_report_igdb_steam_store_browser_page_pairing";
  pairing_id: string;
  pairing_token: string;
  bridge_nonce: string;
  expires_at: string;
  capture_protocol: "steam_store_browser_parser_capsule_v1";
  research_object: SteamBrowserHandoffResearchObject;
}

export interface SteamPlayerFeedbackBrowserHandoffPairingData {
  operation: "research_report_igdb_steam_store_player_feedback_browser_page_pairing";
  pairing_id: string;
  pairing_token: string;
  bridge_nonce: string;
  expires_at: string;
  capture_protocol: "steam_store_browser_parser_capsule_v1";
  research_object: SteamBrowserHandoffResearchObject;
}

export interface SteamBrowserHandoffCancelData {
  operation: "research_report_igdb_steam_store_browser_page_pairing_cancel";
  pairing_id: string;
  cancelled: true;
  cancel_reason: "user_cancelled";
}

export interface SteamPlayerFeedbackBrowserHandoffCancelData {
  operation: "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel";
  pairing_id: string;
  cancelled: true;
  cancel_reason: "user_cancelled";
}

export interface SteamBrowserSourceHandoff {
  method: "webextension_active_tab";
  capture_protocol: "steam_store_browser_parser_capsule_v1";
  explicit_user_action: "send_current_steam_page";
  user_completion_attestation: "manual_provider_access_outside_gmi";
  backend_fetched_accepted_page: false;
  challenge_automation_performed: false;
  cookie_or_account_state_imported: false;
  raw_capture_retained: false;
}

export interface SelectedIgdbSteamBrowserAutomaticResearchReportRunData {
  operation: "research_report_igdb_steam_store_browser_page_run";
  research_sources: SelectedIgdbSteamResearchSources;
  coverage: LimitedMultiSourceCoverage;
  source_handoff: SteamBrowserSourceHandoff;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export interface SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData {
  operation: "research_report_igdb_steam_store_player_feedback_browser_page_run";
  research_sources: SelectedIgdbSteamPlayerFeedbackResearchSources;
  coverage: LimitedBilingualPlayerFeedbackCoverage;
  source_handoff: SteamBrowserSourceHandoff;
  rendered_markdown: string;
  json_export: AutomaticResearchReportExport;
  run_metadata: AutomaticResearchReportRunMetadata;
  history_capture: AutomaticReportHistoryCaptureStatus;
}

export type AutomaticReportResultData =
  | AutomaticResearchReportRunData
  | SelectedIgdbAutomaticResearchReportRunData
  | SelectedWikidataAutomaticResearchReportRunData
  | SelectedIgdbWikidataAutomaticResearchReportRunData
  | SelectedIgdbSteamAutomaticResearchReportRunData
  | SelectedIgdbSteamBrowserAutomaticResearchReportRunData
  | SelectedIgdbSteamPlayerFeedbackResearchReportRunData
  | SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData;

/** A wire mode selects an actual contract; no capture field is synthesized. */
export type ReportWireMode = "filesystem" | "bff";
export type ReportForMode<T, Mode extends ReportWireMode> =
  Mode extends "bff" ? Omit<T, "history_capture"> : T;
type WithoutCapture<T> = T extends unknown ? Omit<T, "history_capture"> : never;
export type SelectedReportCore = WithoutCapture<Exclude<
  AutomaticReportResultData, AutomaticResearchReportRunData
>> | ItadPriceSnapshotRunData | OpenCriticRunData;
export type AutomaticReportPresentationData = AutomaticResearchReportRunData | SelectedReportCore;

const SOURCE_FAMILIES = new Set<AutomaticReportSourceFamily>([
  "identity_official_metadata", "official_product_page", "official_announcement",
  "player_feedback", "competitor_context", "analyst_supplied"
]);
const FACT_TYPES = new Set<AutomaticReportFactType>([
  "game_profile", "product_positioning", "core_experience", "strength_signal",
  "weakness_signal", "player_feedback_signal", "competitor_signal",
  "recent_development", "opportunity_signal", "risk_signal", "next_check", "limitation"
]);
const CLASSIFICATIONS = new Set<AutomaticReportClassification>([
  "observation", "quotation_summary", "analysis_inference"
]);
const SECTION_STATUSES = new Set<AutomaticReportSectionStatus>([
  "available", "insufficient_evidence", "not_collected", "source_unavailable", "conflicting_sources"
]);
const IMPORTANCE = new Set<AutomaticReportImportance>(["primary", "supporting"]);
const PROVIDERS = new Set(["mock", "openai"]);
const PROVIDER_MODES = new Set(["offline", "online"]);
const HISTORY_CAPTURE_STATUSES = new Set<AutomaticReportHistoryCaptureStatus>([
  "saved", "not_configured", "save_failed"
]);
const REPORT_ID = /^report-[0-9a-f]{12}$/;
const GAME_ID = /^game-[0-9a-f]{12}$/;
const SOURCE_ID = /^src-[0-9a-f]{12}$/;
const FACT_ID = /^fact-[0-9a-f]{12}$/;
const CLAIM_ID = /^claim-[0-9a-f]{12}$/;
const SHA256 = /^[0-9a-f]{64}$/;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const hasExactKeys = (value: unknown, keys: readonly string[]): value is Record<string, unknown> =>
  isRecord(value) && Object.keys(value).length === keys.length &&
  keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
function hasResultKeys(value: unknown, fields: readonly string[], mode?: ReportWireMode): value is Record<string, unknown> {
  return hasExactKeys(value, mode === "bff" ? fields.filter((field) => field !== "history_capture") : fields);
}
const isNonEmptyString = (value: unknown): value is string =>
  typeof value === "string" && value.length > 0;
const isHistoryCaptureStatus = (
  value: unknown
): value is AutomaticReportHistoryCaptureStatus =>
  typeof value === "string" &&
  HISTORY_CAPTURE_STATUSES.has(value as AutomaticReportHistoryCaptureStatus);
const isNullableString = (value: unknown): value is string | null =>
  value === null || isNonEmptyString(value);
const isPositiveInteger = (value: unknown): value is number =>
  Number.isInteger(value) && Number(value) > 0;
const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");
const hasUniqueValues = (values: readonly string[]): boolean =>
  new Set(values).size === values.length;
const arraysEqual = (left: readonly string[], right: readonly string[]): boolean =>
  left.length === right.length && left.every((value, index) => value === right[index]);
const isTimestamp = (value: unknown): value is string =>
  typeof value === "string" && /(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value));
const isUtcTimestamp = (value: unknown): value is string =>
  isTimestamp(value) && value.endsWith("Z");
function isHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") return false;
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}
function isBoundedArray(value: unknown, minimum: number, maximum: number): value is unknown[] {
  return Array.isArray(value) && value.length >= minimum && value.length <= maximum;
}

function isExampleSummary(value: unknown): value is ResearchReportExampleSummary {
  return hasExactKeys(value, ["id", "label", "description", "disclosure"]) &&
    isNonEmptyString(value.id) && isNonEmptyString(value.label) &&
    isNonEmptyString(value.description) && isNonEmptyString(value.disclosure);
}

export function isResearchReportExamplesData(value: unknown): value is ResearchReportExamplesData {
  return hasExactKeys(value, ["operation", "examples"]) &&
    value.operation === "research_report_example_list" &&
    Array.isArray(value.examples) && value.examples.length > 0 &&
    value.examples.every(isExampleSummary) &&
    hasUniqueValues(value.examples.map((example) => example.id));
}

function isResearchObject(value: unknown): value is AutomaticReportResearchObject {
  return hasExactKeys(value, [
    "title", "canonical_source", "canonical_source_id", "canonical_url", "revision", "research_object_id"
  ]) && isNonEmptyString(value.title) && isNonEmptyString(value.canonical_source) &&
    isNonEmptyString(value.canonical_source_id) && isHttpUrl(value.canonical_url) &&
    isPositiveInteger(value.revision) && typeof value.research_object_id === "string" &&
    GAME_ID.test(value.research_object_id);
}

function isSourceRecord(value: unknown): value is AutomaticReportSourceRecord {
  return hasExactKeys(value, [
    "source_id", "research_object_id", "research_object_revision", "source_family", "source_type",
    "source_label", "canonical_url", "provider_source_id", "retrieved_at", "published_at", "language",
    "platform", "region", "time_scope", "attribution", "reuse_note", "content_sha256", "safe_excerpt",
    "validation_outcome"
  ]) && typeof value.source_id === "string" && SOURCE_ID.test(value.source_id) &&
    typeof value.research_object_id === "string" && GAME_ID.test(value.research_object_id) &&
    isPositiveInteger(value.research_object_revision) && SOURCE_FAMILIES.has(value.source_family as AutomaticReportSourceFamily) &&
    isNonEmptyString(value.source_type) && isNonEmptyString(value.source_label) && isHttpUrl(value.canonical_url) &&
    isNonEmptyString(value.provider_source_id) && isTimestamp(value.retrieved_at) &&
    (value.published_at === null || isTimestamp(value.published_at)) && isNullableString(value.language) &&
    isNullableString(value.platform) && isNullableString(value.region) && isNullableString(value.time_scope) &&
    isNonEmptyString(value.attribution) && isNonEmptyString(value.reuse_note) &&
    typeof value.content_sha256 === "string" && SHA256.test(value.content_sha256) &&
    isNonEmptyString(value.safe_excerpt) && value.safe_excerpt.length <= 500 &&
    value.validation_outcome === "validated";
}

function isSourceReference(value: unknown): value is AutomaticReportSourceReference {
  return hasExactKeys(value, ["source_id", "locator"]) && typeof value.source_id === "string" &&
    SOURCE_ID.test(value.source_id) && isNonEmptyString(value.locator);
}

function isStructuredFact(value: unknown): value is AutomaticReportStructuredFact {
  return hasExactKeys(value, [
    "fact_type", "subject", "statement", "classification", "source_references", "conflict_group",
    "limitation", "fact_id", "research_object_id", "research_object_revision"
  ]) && FACT_TYPES.has(value.fact_type as AutomaticReportFactType) && isNonEmptyString(value.subject) &&
    isNonEmptyString(value.statement) && CLASSIFICATIONS.has(value.classification as AutomaticReportClassification) &&
    isBoundedArray(value.source_references, 1, 8) && value.source_references.every(isSourceReference) &&
    hasUniqueValues(value.source_references.map((reference) => `${reference.source_id}\u0000${reference.locator}`)) &&
    isNullableString(value.conflict_group) && isNullableString(value.limitation) &&
    typeof value.fact_id === "string" && FACT_ID.test(value.fact_id) &&
    typeof value.research_object_id === "string" && GAME_ID.test(value.research_object_id) &&
    isPositiveInteger(value.research_object_revision);
}

function isClaim(value: unknown): value is AutomaticReportClaim {
  return hasExactKeys(value, [
    "title", "statement", "classification", "fact_ids", "importance", "claim_id",
    "research_object_id", "research_object_revision", "section_id"
  ]) && isNonEmptyString(value.title) && isNonEmptyString(value.statement) &&
    CLASSIFICATIONS.has(value.classification as AutomaticReportClassification) &&
    isBoundedArray(value.fact_ids, 1, 12) && isStringArray(value.fact_ids) &&
    value.fact_ids.every((id) => FACT_ID.test(id)) && hasUniqueValues(value.fact_ids) &&
    IMPORTANCE.has(value.importance as AutomaticReportImportance) &&
    typeof value.claim_id === "string" && CLAIM_ID.test(value.claim_id) &&
    typeof value.research_object_id === "string" && GAME_ID.test(value.research_object_id) &&
    isPositiveInteger(value.research_object_revision) &&
    AUTOMATIC_REPORT_SECTION_IDS.includes(value.section_id as AutomaticReportSectionId);
}

function isSection(value: unknown): value is AutomaticReportSection {
  if (!hasExactKeys(value, ["section_id", "title", "status", "summary", "limitation", "claim_ids"]) ||
      !AUTOMATIC_REPORT_SECTION_IDS.includes(value.section_id as AutomaticReportSectionId) ||
      !isNonEmptyString(value.title) || !SECTION_STATUSES.has(value.status as AutomaticReportSectionStatus) ||
      !isNullableString(value.summary) || !isNullableString(value.limitation) || !isStringArray(value.claim_ids) ||
      !value.claim_ids.every((id) => CLAIM_ID.test(id)) || !hasUniqueValues(value.claim_ids)) return false;
  return value.status === "available"
    ? value.summary !== null && value.claim_ids.length > 0
    : value.limitation !== null && value.claim_ids.length === 0;
}

function isAuditRow(value: unknown): value is AutomaticReportAuditRow {
  return hasExactKeys(value, ["claim_id", "section_id", "resolved_fact_ids", "resolved_source_ids"]) &&
    typeof value.claim_id === "string" && CLAIM_ID.test(value.claim_id) &&
    AUTOMATIC_REPORT_SECTION_IDS.includes(value.section_id as AutomaticReportSectionId) &&
    isBoundedArray(value.resolved_fact_ids, 1, 12) && isStringArray(value.resolved_fact_ids) &&
    value.resolved_fact_ids.every((id) => FACT_ID.test(id)) && hasUniqueValues(value.resolved_fact_ids) &&
    isBoundedArray(value.resolved_source_ids, 1, 96) && isStringArray(value.resolved_source_ids) &&
    value.resolved_source_ids.every((id) => SOURCE_ID.test(id)) && hasUniqueValues(value.resolved_source_ids);
}

function isProviderMetadata(value: unknown): value is AutomaticReportProviderMetadata {
  return hasExactKeys(value, [
    "provider", "mode", "extractor_model", "extractor_prompt_version", "synthesizer_model",
    "synthesizer_prompt_version", "provider_call_count"
  ]) && PROVIDERS.has(String(value.provider)) && PROVIDER_MODES.has(String(value.mode)) &&
    isNonEmptyString(value.extractor_model) && isNonEmptyString(value.extractor_prompt_version) &&
    isNonEmptyString(value.synthesizer_model) && isNonEmptyString(value.synthesizer_prompt_version) &&
    Number.isInteger(value.provider_call_count) && Number(value.provider_call_count) >= 0 &&
    Number(value.provider_call_count) <= 2 &&
    ((value.provider === "mock" && value.mode === "offline" && value.provider_call_count === 0) ||
      (value.provider === "openai" && value.mode === "online" && value.provider_call_count === 2));
}

export function isRunMetadata(value: unknown): value is AutomaticResearchReportRunMetadata {
  return hasExactKeys(value, [
    "schema_version", "report_contract_version", "report_id", "generated_at", "provider", "provider_mode",
    "extractor_model", "extractor_prompt_version", "synthesizer_model", "synthesizer_prompt_version",
    "provider_call_count"
  ]) && value.schema_version === "automatic_research_report_v1" &&
    value.report_contract_version === "general_game_report_v1" && typeof value.report_id === "string" &&
    REPORT_ID.test(value.report_id) && isUtcTimestamp(value.generated_at) && PROVIDERS.has(String(value.provider)) &&
    PROVIDER_MODES.has(String(value.provider_mode)) && isNonEmptyString(value.extractor_model) &&
    isNonEmptyString(value.extractor_prompt_version) && isNonEmptyString(value.synthesizer_model) &&
    isNonEmptyString(value.synthesizer_prompt_version) && Number.isInteger(value.provider_call_count) &&
    Number(value.provider_call_count) >= 0 && Number(value.provider_call_count) <= 2;
}

function isExportShape(value: unknown): value is AutomaticResearchReportExport {
  return hasExactKeys(value, [
    "schema_version", "report_contract_version", "report_id", "research_object", "source_records",
    "structured_facts", "report_claims", "sections", "top_finding_claim_ids", "claim_evidence_audit",
    "provider_metadata", "generated_at", "markdown"
  ]) && value.schema_version === "automatic_research_report_v1" &&
    value.report_contract_version === "general_game_report_v1" && typeof value.report_id === "string" &&
    REPORT_ID.test(value.report_id) && isResearchObject(value.research_object) &&
    isBoundedArray(value.source_records, 1, 12) && value.source_records.every(isSourceRecord) &&
    isBoundedArray(value.structured_facts, 1, 64) && value.structured_facts.every(isStructuredFact) &&
    isBoundedArray(value.report_claims, 1, 48) && value.report_claims.every(isClaim) &&
    Array.isArray(value.sections) && value.sections.length === 12 && value.sections.every(isSection) &&
    isBoundedArray(value.top_finding_claim_ids, 1, 5) && isStringArray(value.top_finding_claim_ids) &&
    value.top_finding_claim_ids.every((id) => CLAIM_ID.test(id)) && hasUniqueValues(value.top_finding_claim_ids) &&
    isBoundedArray(value.claim_evidence_audit, 1, 48) && value.claim_evidence_audit.every(isAuditRow) &&
    isProviderMetadata(value.provider_metadata) && isUtcTimestamp(value.generated_at) && isNonEmptyString(value.markdown);
}

function relationshipsAreValid(report: AutomaticResearchReportExport): boolean {
  const objectId = report.research_object.research_object_id;
  const revision = report.research_object.revision;
  const sourceIds = report.source_records.map((source) => source.source_id);
  const factIds = report.structured_facts.map((fact) => fact.fact_id);
  const claimIds = report.report_claims.map((claim) => claim.claim_id);
  if (!hasUniqueValues(sourceIds) || !hasUniqueValues(factIds) || !hasUniqueValues(claimIds)) return false;
  if (report.source_records.some((source) => source.research_object_id !== objectId ||
      source.research_object_revision !== revision)) return false;
  const sources = new Map(report.source_records.map((source) => [source.source_id, source]));
  if (report.structured_facts.some((fact) => fact.research_object_id !== objectId ||
      fact.research_object_revision !== revision || fact.source_references.some((reference) => !sources.has(reference.source_id)))) return false;
  const facts = new Map(report.structured_facts.map((fact) => [fact.fact_id, fact]));
  if (report.report_claims.some((claim) => {
    if (claim.research_object_id !== objectId || claim.research_object_revision !== revision ||
        claim.fact_ids.some((factId) => !facts.has(factId))) return true;
    const classifications = new Set(claim.fact_ids.map((factId) => facts.get(factId)?.classification));
    if (classifications.has("analysis_inference") && claim.classification !== "analysis_inference") return true;
    if (claim.classification === "observation" &&
        (classifications.size !== 1 || !classifications.has("observation"))) return true;
    return claim.classification === "quotation_summary" && classifications.has("analysis_inference");
  })) return false;
  const claims = new Map(report.report_claims.map((claim) => [claim.claim_id, claim]));
  if (!arraysEqual(report.sections.map((section) => section.section_id), AUTOMATIC_REPORT_SECTION_IDS)) return false;
  const sectionClaimIds = report.sections.flatMap((section) => section.claim_ids);
  if (!arraysEqual(sectionClaimIds, claimIds)) return false;
  for (const section of report.sections) {
    if (section.claim_ids.some((claimId) => claims.get(claimId)?.section_id !== section.section_id)) return false;
  }
  const primaryClaimIds = report.report_claims
    .filter((claim) => claim.importance === "primary")
    .map((claim) => claim.claim_id);
  if (!arraysEqual(report.top_finding_claim_ids, primaryClaimIds)) return false;
  if (report.claim_evidence_audit.length !== claimIds.length ||
      !hasUniqueValues(report.claim_evidence_audit.map((row) => row.claim_id))) return false;
  const audits = new Map(report.claim_evidence_audit.map((row) => [row.claim_id, row]));
  for (const claim of report.report_claims) {
    const audit = audits.get(claim.claim_id);
    if (!audit || audit.section_id !== claim.section_id || !arraysEqual(audit.resolved_fact_ids, claim.fact_ids)) return false;
    const resolvedSources: string[] = [];
    for (const factId of claim.fact_ids) {
      for (const reference of facts.get(factId)?.source_references ?? []) {
        if (!resolvedSources.includes(reference.source_id)) resolvedSources.push(reference.source_id);
      }
    }
    if (!arraysEqual(audit.resolved_source_ids, resolvedSources)) return false;
  }
  return true;
}

export function isAutomaticResearchReportExport(
  value: unknown
): value is AutomaticResearchReportExport {
  return isExportShape(value) && relationshipsAreValid(value);
}

export function isAutomaticResearchReportRunData(
  value: unknown,
  expectedExample?: ResearchReportExampleSummary | string
): value is AutomaticResearchReportRunData {
  if (!hasExactKeys(value, ["operation", "example", "rendered_markdown", "json_export", "run_metadata"]) ||
      value.operation !== "research_report_example_run" || !isExampleSummary(value.example) ||
      !isNonEmptyString(value.rendered_markdown) ||
      !isAutomaticResearchReportExport(value.json_export) ||
      !isRunMetadata(value.run_metadata)) return false;
  const expectedId = typeof expectedExample === "string" ? expectedExample : expectedExample?.id;
  if (expectedId !== undefined && value.example.id !== expectedId) return false;
  if (typeof expectedExample === "object" && (
    value.example.label !== expectedExample.label || value.example.description !== expectedExample.description ||
    value.example.disclosure !== expectedExample.disclosure
  )) return false;
  const report = value.json_export;
  return value.rendered_markdown === report.markdown &&
    runMetadataMatchesReport(value.run_metadata, report);
}

export function runMetadataMatchesReport(
  metadata: AutomaticResearchReportRunMetadata,
  report: AutomaticResearchReportExport
): boolean {
  return metadata.schema_version === report.schema_version &&
    metadata.report_contract_version === report.report_contract_version &&
    metadata.report_id === report.report_id && metadata.generated_at === report.generated_at &&
    metadata.provider === report.provider_metadata.provider &&
    metadata.provider_mode === report.provider_metadata.mode &&
    metadata.extractor_model === report.provider_metadata.extractor_model &&
    metadata.extractor_prompt_version === report.provider_metadata.extractor_prompt_version &&
    metadata.synthesizer_model === report.provider_metadata.synthesizer_model &&
    metadata.synthesizer_prompt_version === report.provider_metadata.synthesizer_prompt_version &&
    metadata.provider_call_count === report.provider_metadata.provider_call_count;
}

function isExactIgdbGameUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "www.igdb.com" &&
      url.port === "" && url.username === "" && url.password === "" &&
      url.search === "" && url.hash === "" &&
      /^\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?\/?$/.test(url.pathname) &&
      !url.pathname.includes("%") && !url.pathname.includes("//");
  } catch {
    return false;
  }
}

export function isSelectedIgdbAutomaticResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbAutomaticResearchReportRunData, Mode> {
  if (!hasResultKeys(value, [
    "operation", "research_source", "rendered_markdown", "json_export", "run_metadata",
    "history_capture"
  ], mode) || value.operation !== "research_report_igdb_game_profile_run" ||
      !hasExactKeys(value.research_source, ["provider", "source_game_id", "title"]) ||
      value.research_source.provider !== "igdb" ||
      !isPositiveInteger(value.research_source.source_game_id) ||
      !isNonEmptyString(value.research_source.title) ||
      !isNonEmptyString(value.rendered_markdown) ||
      !isAutomaticResearchReportExport(value.json_export) ||
      !isRunMetadata(value.run_metadata) ||
      !(mode === "bff" || isHistoryCaptureStatus(value.history_capture))) return false;
  const source = value.research_source;
  const report = value.json_export;
  const object = report.research_object;
  if (source.source_game_id !== expected.sourceGameId || source.title !== expected.title ||
      object.canonical_source !== "IGDB" || object.canonical_source_id !== String(expected.sourceGameId) ||
      object.title !== expected.title || object.revision !== expected.selectionRevision ||
      !isExactIgdbGameUrl(object.canonical_url) || report.source_records.length !== 1) return false;
  const record = report.source_records[0];
  return record.source_family === "identity_official_metadata" &&
    record.source_type === "igdb_game_profile" &&
    record.provider_source_id === String(expected.sourceGameId) &&
    record.canonical_url === object.canonical_url && isExactIgdbGameUrl(record.canonical_url) &&
    report.provider_metadata.provider === "openai" &&
    report.provider_metadata.mode === "online" &&
    report.provider_metadata.provider_call_count === 2 &&
    value.rendered_markdown === report.markdown &&
    runMetadataMatchesReport(value.run_metadata, report);
}

function isExactWikidataEntityUrl(value: string, qid: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "www.wikidata.org" &&
      url.port === "" && url.username === "" && url.password === "" &&
      url.search === "" && url.hash === "" && url.pathname === `/wiki/${qid}`;
  } catch {
    return false;
  }
}

export function isSelectedWikidataAutomaticResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedWikidataAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedWikidataAutomaticResearchReportRunData, Mode> {
  if (!hasResultKeys(value, [
    "operation", "research_source", "rendered_markdown", "json_export", "run_metadata",
    "history_capture"
  ], mode) || value.operation !== "research_report_wikidata_game_profile_run" ||
      !hasExactKeys(value.research_source, [
        "provider", "wikidata_qid", "title", "selected_match_id",
        "aggregation_revision", "selection_revision"
      ]) || value.research_source.provider !== "wikidata" ||
      typeof value.research_source.wikidata_qid !== "string" ||
      !/^Q[1-9][0-9]*$/.test(value.research_source.wikidata_qid) ||
      !isBoundedNormalizedTitle(value.research_source.title) ||
      typeof value.research_source.selected_match_id !== "string" ||
      !/^gim-[0-9a-f]{12}$/.test(value.research_source.selected_match_id) ||
      typeof value.research_source.aggregation_revision !== "string" ||
      !/^agr-[0-9a-f]{12}$/.test(value.research_source.aggregation_revision) ||
      !isPositiveInteger(value.research_source.selection_revision) ||
      !isNonEmptyString(value.rendered_markdown) ||
      !isAutomaticResearchReportExport(value.json_export) ||
      !isRunMetadata(value.run_metadata) ||
      !(mode === "bff" || isHistoryCaptureStatus(value.history_capture))) return false;
  const source = value.research_source;
  const report = value.json_export;
  const object = report.research_object;
  if (source.wikidata_qid !== expected.wikidataQid ||
      source.selected_match_id !== expected.selectedMatchId ||
      source.aggregation_revision !== expected.aggregationRevision ||
      source.selection_revision !== expected.selectionRevision ||
      object.canonical_source !== "Wikidata" ||
      object.canonical_source_id !== expected.wikidataQid ||
      object.title !== source.title || object.revision !== expected.selectionRevision ||
      !isExactWikidataEntityUrl(object.canonical_url, expected.wikidataQid) ||
      report.source_records.length !== 1) return false;
  const record = report.source_records[0];
  return record.source_family === "identity_official_metadata" &&
    record.source_type === "wikidata_game_profile" &&
    record.provider_source_id === expected.wikidataQid &&
    record.canonical_url === object.canonical_url &&
    isExactWikidataEntityUrl(record.canonical_url, expected.wikidataQid) &&
    report.provider_metadata.provider === "openai" &&
    report.provider_metadata.mode === "online" &&
    report.provider_metadata.provider_call_count === 2 &&
    report.provider_metadata.extractor_prompt_version ===
      "openai-research-selected-wikidata-profile-fact-extractor-v1" &&
    value.rendered_markdown === report.markdown &&
    runMetadataMatchesReport(value.run_metadata, report);
}

const G11C_SOURCE_ERROR_CODES = new Set([
  "identity_authentication", "source_timeout", "source_rate_limited",
  "source_upstream", "source_response_invalid"
]);
const G11C_FIELDS = ["release_date", "platform", "game_mode"] as const;

function isG11cSourceErrorCode(value: unknown): boolean {
  return value === null ||
    (typeof value === "string" && G11C_SOURCE_ERROR_CODES.has(value));
}

function isG11cRevalidation(value: unknown, provider: "igdb" | "wikidata"): boolean {
  return hasExactKeys(value, ["provider", "status", "source_error_code"]) &&
    value.provider === provider &&
    ["revalidated", "unavailable", "failed"].includes(String(value.status)) &&
    isG11cSourceErrorCode(value.source_error_code) &&
    ((value.status === "revalidated" && value.source_error_code === null) ||
      (value.status !== "revalidated" && value.source_error_code !== null));
}

function isG11cCoverageItem(
  value: unknown,
  provider: "igdb" | "wikidata"
): value is G11cSourceCoverageItem {
  if (!hasExactKeys(value, [
    "provider", "status", "source_id", "source_error_code", "explanation"
  ]) || value.provider !== provider ||
      !["collected", "unavailable", "failed"].includes(String(value.status)) ||
      !isG11cSourceErrorCode(value.source_error_code) ||
      !isNonEmptyString(value.explanation)) return false;
  return value.status === "collected"
    ? typeof value.source_id === "string" && SOURCE_ID.test(value.source_id) &&
      value.source_error_code === null
    : value.source_id === null && value.source_error_code !== null;
}

function isG11cObservation(
  value: unknown,
  provider: "igdb" | "wikidata",
  field: G11cConflictGroup["comparison_field"]
): value is G11cConflictObservation {
  const pointer = field === "release_date"
    ? provider === "igdb" ? "first_release_date" : "publication_dates"
    : field === "platform" ? "platforms" : "game_modes";
  const schema = provider === "igdb"
    ? "igdb_game_profile_source_v1"
    : "wikidata_game_profile_source_v1";
  if (!hasExactKeys(value, [
    "provider", "source_id", "locator", "canonical_values", "language", "precision"
  ]) || value.provider !== provider || typeof value.source_id !== "string" ||
      !SOURCE_ID.test(value.source_id) ||
      value.locator !== `json:${schema}#/${pointer}` ||
      !isBoundedArray(value.canonical_values, 1, 24) ||
      !isStringArray(value.canonical_values) ||
      !value.canonical_values.every(isNonEmptyString) ||
      !hasUniqueValues(value.canonical_values) ||
      !arraysEqual(value.canonical_values, [...value.canonical_values].sort()) ||
      !(value.language === null || isNonEmptyString(value.language))) return false;
  if (value.precision !== null &&
      (!isBoundedArray(value.precision, 1, 24) ||
       !value.precision.every((item) =>
         typeof item === "number" && Number.isInteger(item)))) return false;
  if (field === "release_date") {
    return value.language === null && Array.isArray(value.precision) &&
      value.precision.every((item) =>
        typeof item === "number" && [9, 10, 11].includes(item));
  }
  return value.precision === null &&
    value.language === (provider === "igdb" ? "und" : "en");
}

function isG11cConflictGroup(value: unknown): value is G11cConflictGroup {
  if (!hasExactKeys(value, [
    "conflict_group_id", "comparison_field", "status", "observations"
  ]) || typeof value.conflict_group_id !== "string" ||
      !/^cfg-[0-9a-f]{12}$/.test(value.conflict_group_id) ||
      !G11C_FIELDS.includes(value.comparison_field as typeof G11C_FIELDS[number]) ||
      value.status !== "unresolved_difference" ||
      !Array.isArray(value.observations) || value.observations.length !== 2) return false;
  const field = value.comparison_field as G11cConflictGroup["comparison_field"];
  return isG11cObservation(value.observations[0], "igdb", field) &&
    isG11cObservation(value.observations[1], "wikidata", field);
}

export function isSelectedIgdbWikidataResearchReportJsonExport(
  value: unknown
): value is SelectedIgdbWikidataResearchReportJsonExport {
  if (!hasExactKeys(value, [
    "schema_version", "selection_binding", "source_coverage",
    "conflict_groups", "report", "markdown"
  ]) || value.schema_version !== "selected_igdb_wikidata_research_report_v1" ||
      !isNonEmptyString(value.markdown) ||
      !isAutomaticResearchReportExport(value.report)) return false;

  const binding = value.selection_binding;
  if (!hasExactKeys(binding, [
    "binding_mode", "selected_match_id", "selected_title", "match_classification",
    "aggregation_revision", "selection_revision", "source_revalidation_status",
    "fresh_cross_source_relation", "historical_aggregation_revalidated"
  ]) || binding.binding_mode !==
      "stateless_self_consistency_and_fresh_source_revalidation" ||
      typeof binding.selected_match_id !== "string" ||
      !/^gim-[0-9a-f]{12}$/.test(binding.selected_match_id) ||
      !isBoundedNormalizedTitle(binding.selected_title) ||
      !["strong_match", "possible_match"].includes(String(binding.match_classification)) ||
      typeof binding.aggregation_revision !== "string" ||
      !/^agr-[0-9a-f]{12}$/.test(binding.aggregation_revision) ||
      !isPositiveInteger(binding.selection_revision) ||
      !Array.isArray(binding.source_revalidation_status) ||
      binding.source_revalidation_status.length !== 2 ||
      !isG11cRevalidation(binding.source_revalidation_status[0], "igdb") ||
      !isG11cRevalidation(binding.source_revalidation_status[1], "wikidata") ||
      !["revalidated", "relation_unverified"].includes(
        String(binding.fresh_cross_source_relation)
      ) || binding.historical_aggregation_revalidated !== false) return false;

  const coverage = value.source_coverage;
  if (!hasExactKeys(coverage, [
    "requested_source_count", "collected_source_count", "publication_mode",
    "independent_triangulation", "sources", "limitation_codes"
  ]) || coverage.requested_source_count !== 2 ||
      ![1, 2].includes(Number(coverage.collected_source_count)) ||
      !["combined", "igdb_partial", "wikidata_partial"].includes(
        String(coverage.publication_mode)
      ) || coverage.independent_triangulation !== false ||
      !Array.isArray(coverage.sources) || coverage.sources.length !== 2 ||
      !isG11cCoverageItem(coverage.sources[0], "igdb") ||
      !isG11cCoverageItem(coverage.sources[1], "wikidata") ||
      !Array.isArray(coverage.limitation_codes) ||
      !coverage.limitation_codes.every((code) =>
        code === "source_local_fact_representation_incomplete") ||
      !hasUniqueValues(coverage.limitation_codes)) return false;

  const collected = coverage.sources.filter((item) => item.status === "collected");
  if (collected.length !== coverage.collected_source_count ||
      (coverage.publication_mode === "combined" && collected.length !== 2) ||
      (coverage.publication_mode === "igdb_partial" &&
       coverage.sources[0].status !== "collected") ||
      (coverage.publication_mode === "wikidata_partial" &&
       coverage.sources[1].status !== "collected")) return false;

  if (!Array.isArray(value.conflict_groups)) return false;
  const conflictGroups = value.conflict_groups;
  if (conflictGroups.length > 3 ||
      !conflictGroups.every(isG11cConflictGroup) ||
      !hasUniqueValues(conflictGroups.map((group) => group.conflict_group_id)) ||
      !arraysEqual(
        conflictGroups.map((group) => group.comparison_field),
        G11C_FIELDS.filter((field) =>
          conflictGroups.some((group) => group.comparison_field === field))
      )) return false;

  const report = value.report;
  if (report.research_object.canonical_source !==
        "Provider-neutral selected game identity" ||
      report.research_object.canonical_source_id !== binding.selected_match_id ||
      report.research_object.title !== binding.selected_title ||
      report.research_object.revision !== binding.selection_revision) return false;
  const expectedTypes = coverage.publication_mode === "combined"
    ? ["igdb_game_profile", "wikidata_game_profile"]
    : coverage.publication_mode === "igdb_partial"
      ? ["igdb_game_profile"] : ["wikidata_game_profile"];
  const collectedSourceIds = collected.map((item) => item.source_id);
  if (!collectedSourceIds.every(
    (sourceId): sourceId is string => typeof sourceId === "string"
  )) return false;
  if (!arraysEqual(report.source_records.map((source) => source.source_type), expectedTypes) ||
      !arraysEqual(
        report.source_records.map((source) => source.source_id),
        collectedSourceIds
      )) return false;

  const factsByGroup = new Map<string, AutomaticReportStructuredFact[]>();
  for (const fact of report.structured_facts) {
    if (!fact.conflict_group) continue;
    factsByGroup.set(fact.conflict_group, [
      ...(factsByGroup.get(fact.conflict_group) ?? []), fact
    ]);
  }
  if (!arraysEqual([...factsByGroup.keys()].sort(),
      conflictGroups.map((group) => group.conflict_group_id).sort())) return false;
  for (const group of conflictGroups) {
    const facts = factsByGroup.get(group.conflict_group_id) ?? [];
    if (facts.length !== 2 || group.observations.some((observation) =>
      !facts.some((fact) => fact.source_references.some((reference) =>
        reference.source_id === observation.source_id &&
        reference.locator === observation.locator)))) return false;
  }

  return report.provider_metadata.provider === "openai" &&
    report.provider_metadata.mode === "online" &&
    report.provider_metadata.provider_call_count === 2 &&
    report.provider_metadata.extractor_prompt_version ===
      "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1" &&
    value.markdown.endsWith(report.markdown);
}

export function isPublishedAutomaticReportJson(
  value: unknown, mode: ReportWireMode = "filesystem"
): value is AutomaticResearchReportExport |
  SelectedIgdbWikidataResearchReportJsonExport | ItadPriceSnapshotExport | OpenCriticExport {
  return isAutomaticResearchReportExport(value) ||
    isSelectedIgdbWikidataResearchReportJsonExport(value) ||
    (mode === "bff" && (isItadPriceSnapshotExport(value) || isOpenCriticExport(value)));
}

export function isSelectedIgdbWikidataAutomaticResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedIgdbWikidataAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbWikidataAutomaticResearchReportRunData, Mode> {
  if (!hasResultKeys(value, [
    "operation", "rendered_markdown", "json_export", "run_metadata", "history_capture"
  ], mode) || value.operation !== "research_report_igdb_wikidata_game_profile_run" ||
      !isNonEmptyString(value.rendered_markdown) ||
      !isRunMetadata(value.run_metadata) ||
      !(mode === "bff" || isHistoryCaptureStatus(value.history_capture)) ||
      !isSelectedIgdbWikidataResearchReportJsonExport(value.json_export) ||
      value.rendered_markdown !== value.json_export.markdown) return false;
  const outer = value.json_export;
  const binding = outer.selection_binding;
  if (!hasExactKeys(binding, [
    "binding_mode", "selected_match_id", "selected_title", "match_classification",
    "aggregation_revision", "selection_revision", "source_revalidation_status",
    "fresh_cross_source_relation", "historical_aggregation_revalidated"
  ]) || binding.binding_mode !==
      "stateless_self_consistency_and_fresh_source_revalidation" ||
      binding.selected_match_id !== expected.selectedMatchId ||
      binding.selected_title !== expected.selectedTitle ||
      binding.match_classification !== expected.matchClassification ||
      binding.aggregation_revision !== expected.aggregationRevision ||
      binding.selection_revision !== expected.selectionRevision ||
      !Array.isArray(binding.source_revalidation_status) ||
      binding.source_revalidation_status.length !== 2 ||
      !isG11cRevalidation(binding.source_revalidation_status[0], "igdb") ||
      !isG11cRevalidation(binding.source_revalidation_status[1], "wikidata") ||
      !["revalidated", "relation_unverified"].includes(
        String(binding.fresh_cross_source_relation)
      ) || binding.historical_aggregation_revalidated !== false) return false;
  const coverage = outer.source_coverage;
  if (!hasExactKeys(coverage, [
    "requested_source_count", "collected_source_count", "publication_mode",
    "independent_triangulation", "sources", "limitation_codes"
  ]) || coverage.requested_source_count !== 2 ||
      ![1, 2].includes(Number(coverage.collected_source_count)) ||
      !["combined", "igdb_partial", "wikidata_partial"].includes(
        String(coverage.publication_mode)
      ) || coverage.independent_triangulation !== false ||
      !Array.isArray(coverage.sources) || coverage.sources.length !== 2 ||
      !isG11cCoverageItem(coverage.sources[0], "igdb") ||
      !isG11cCoverageItem(coverage.sources[1], "wikidata") ||
      !Array.isArray(coverage.limitation_codes) ||
      !coverage.limitation_codes.every((code) =>
        code === "source_local_fact_representation_incomplete") ||
      !hasUniqueValues(coverage.limitation_codes)) return false;
  const collected = coverage.sources.filter((item) => item.status === "collected");
  if (collected.length !== coverage.collected_source_count ||
      (coverage.publication_mode === "combined" && collected.length !== 2) ||
      (coverage.publication_mode === "igdb_partial" &&
       coverage.sources[0].status !== "collected") ||
      (coverage.publication_mode === "wikidata_partial" &&
       coverage.sources[1].status !== "collected")) return false;
  if (!Array.isArray(outer.conflict_groups) || outer.conflict_groups.length > 3 ||
      !outer.conflict_groups.every(isG11cConflictGroup) ||
      !hasUniqueValues(outer.conflict_groups.map((group) => group.conflict_group_id)) ||
      !arraysEqual(
        outer.conflict_groups.map((group) => group.comparison_field),
        G11C_FIELDS.filter((field) =>
          outer.conflict_groups.some((group) => group.comparison_field === field))
      )) return false;
  const report = outer.report;
  const wikidata = expected.memberSourceReferences[0];
  const igdb = expected.memberSourceReferences[1];
  if (wikidata.provider !== "wikidata" || igdb.provider !== "igdb" ||
      typeof wikidata.providerRecordId !== "string" ||
      !/^Q[1-9][0-9]*$/.test(wikidata.providerRecordId) ||
      typeof igdb.providerRecordId !== "number" ||
      !isPositiveInteger(igdb.providerRecordId) ||
      report.research_object.canonical_source !==
        "Provider-neutral selected game identity" ||
      report.research_object.canonical_source_id !== expected.selectedMatchId ||
      report.research_object.title !== expected.selectedTitle ||
      report.research_object.revision !== expected.selectionRevision ||
      !isExactWikidataEntityUrl(
        report.research_object.canonical_url, wikidata.providerRecordId
      )) return false;
  const expectedTypes = coverage.publication_mode === "combined"
    ? ["igdb_game_profile", "wikidata_game_profile"]
    : coverage.publication_mode === "igdb_partial"
      ? ["igdb_game_profile"] : ["wikidata_game_profile"];
  const collectedSourceIds = collected.map((item) => item.source_id);
  if (!collectedSourceIds.every(
    (sourceId): sourceId is string => typeof sourceId === "string"
  )) return false;
  if (!arraysEqual(report.source_records.map((source) => source.source_type), expectedTypes) ||
      !arraysEqual(
        report.source_records.map((source) => source.source_id),
        collectedSourceIds
      )) return false;
  const factsByGroup = new Map<string, AutomaticReportStructuredFact[]>();
  for (const fact of report.structured_facts) {
    if (!fact.conflict_group) continue;
    factsByGroup.set(fact.conflict_group, [
      ...(factsByGroup.get(fact.conflict_group) ?? []), fact
    ]);
  }
  if (!arraysEqual([...factsByGroup.keys()].sort(),
      outer.conflict_groups.map((group) => group.conflict_group_id).sort())) return false;
  for (const group of outer.conflict_groups) {
    const facts = factsByGroup.get(group.conflict_group_id) ?? [];
    if (facts.length !== 2 || group.observations.some((observation) =>
      !facts.some((fact) => fact.source_references.some((reference) =>
        reference.source_id === observation.source_id &&
        reference.locator === observation.locator)))) return false;
  }
  return report.provider_metadata.provider === "openai" &&
    report.provider_metadata.mode === "online" &&
    report.provider_metadata.provider_call_count === 2 &&
    report.provider_metadata.extractor_prompt_version ===
      "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1" &&
    outer.markdown.endsWith(report.markdown) &&
    runMetadataMatchesReport(value.run_metadata, report);
}

export function automaticResearchReportExport(
  data: AutomaticReportPresentationData
): AutomaticResearchReportExport {
  return data.operation === "research_report_igdb_wikidata_game_profile_run" ||
    data.operation === "research_report_igdb_itad_price_snapshot_run" ||
    data.operation === "research_report_igdb_opencritic_critic_evidence_run"
    ? data.json_export.report
    : data.json_export;
}

function isExactSteamStoreAppUrl(value: string, appId: number): boolean {
  if (!value.startsWith("https://store.steampowered.com/") || value.includes("%")) return false;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "store.steampowered.com" &&
      url.port === "" && url.username === "" && url.password === "" &&
      url.search === "" && url.hash === "" && !url.pathname.includes("//") &&
      new RegExp(`^/app/${appId}(?:/[A-Za-z0-9_-]+)?/?$`).test(url.pathname);
  } catch {
    return false;
  }
}

function isBoundedNormalizedTitle(value: unknown): value is string {
  return isNonEmptyString(value) && value === value.trim() && value === value.normalize("NFC") &&
    Array.from(value).length <= 180 && new TextEncoder().encode(value).length <= 720;
}

export function isSelectedIgdbSteamAutomaticResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbSteamAutomaticResearchReportRunData, Mode> {
  const topKeys = [
    "operation", "research_sources", "coverage", "rendered_markdown", "json_export",
    "run_metadata", "history_capture"
  ];
  if (!hasResultKeys(value, topKeys, mode) ||
      value.operation !== "research_report_igdb_steam_store_profile_run" ||
      !hasExactKeys(value.research_sources, ["igdb_game_profile", "steam_store_product_page"]) ||
      !hasExactKeys(value.research_sources.igdb_game_profile, ["provider", "source_game_id", "title"]) ||
      !hasExactKeys(value.research_sources.steam_store_product_page, [
        "provider", "steam_app_id", "title", "canonical_url"
      ]) || !hasExactKeys(value.coverage, [
        "report_label", "source_count", "collected_dimensions", "not_collected_dimensions",
        "independent_triangulation"
      ]) || !isNonEmptyString(value.rendered_markdown) ||
      !isAutomaticResearchReportExport(value.json_export) ||
      !isRunMetadata(value.run_metadata) ||
      !(mode === "bff" || isHistoryCaptureStatus(value.history_capture))) return false;

  const igdb = value.research_sources.igdb_game_profile;
  const steam = value.research_sources.steam_store_product_page;
  if (igdb.provider !== "igdb" || !isPositiveInteger(igdb.source_game_id) ||
      !isBoundedNormalizedTitle(igdb.title) || steam.provider !== "steam_store" ||
      !isPositiveInteger(steam.steam_app_id) || steam.steam_app_id > 4_294_967_295 ||
      !isBoundedNormalizedTitle(steam.title) || !isNonEmptyString(steam.canonical_url) ||
      !isExactSteamStoreAppUrl(steam.canonical_url, steam.steam_app_id)) return false;
  if (value.coverage.report_label !== "Limited multi-source research report" ||
      value.coverage.source_count !== 2 ||
      !arraysEqual(value.coverage.collected_dimensions as string[], [
        "identity_and_profile_metadata", "official_product_description"
      ]) || !arraysEqual(value.coverage.not_collected_dimensions as string[], [
        "player_feedback", "competitor_context", "recent_official_developments",
        "commercial_market_context"
      ]) || value.coverage.independent_triangulation !== false) return false;

  const report = value.json_export;
  const object = report.research_object;
  if (igdb.source_game_id !== expected.igdbId || igdb.title !== expected.selectedTitle ||
      steam.steam_app_id !== expected.steamAppId || steam.title !== expected.steamExpectedTitle ||
      object.canonical_source !== "IGDB" || object.canonical_source_id !== String(expected.igdbId) ||
      object.title !== expected.selectedTitle || object.revision !== expected.researchObjectRevision ||
      !isExactIgdbGameUrl(object.canonical_url) || report.source_records.length !== 2) return false;
  const [igdbRecord, steamRecord] = report.source_records;
  const hasIgdbProfileFact = report.structured_facts.some((fact) =>
    fact.fact_type === "game_profile" &&
    fact.source_references.some((reference) => reference.source_id === igdbRecord.source_id)
  );
  const hasSteamProductFact = report.structured_facts.some((fact) =>
    (fact.fact_type === "product_positioning" || fact.fact_type === "core_experience") &&
    fact.source_references.some((reference) => reference.source_id === steamRecord.source_id)
  );
  return hasIgdbProfileFact && hasSteamProductFact &&
    igdbRecord.source_family === "identity_official_metadata" &&
    igdbRecord.source_type === "igdb_game_profile" &&
    igdbRecord.provider_source_id === String(expected.igdbId) &&
    igdbRecord.canonical_url === object.canonical_url &&
    isExactIgdbGameUrl(igdbRecord.canonical_url) &&
    steamRecord.source_family === "official_product_page" &&
    steamRecord.source_type === "steam_store_app_page" &&
    steamRecord.provider_source_id === String(expected.steamAppId) &&
    steamRecord.canonical_url === steam.canonical_url &&
    isExactSteamStoreAppUrl(steamRecord.canonical_url, expected.steamAppId) &&
    report.provider_metadata.provider === "openai" &&
    report.provider_metadata.mode === "online" &&
    report.provider_metadata.provider_call_count === 2 &&
    value.rendered_markdown === report.markdown &&
    value.rendered_markdown.includes("Limited multi-source research report") &&
    runMetadataMatchesReport(value.run_metadata, report);
}

function researchObjectMatchesSteamBinding(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject
): value is SteamBrowserHandoffResearchObject {
  const keys = [
    "igdb_id", "selected_title", "steam_app_id", "steam_expected_title",
    "research_object_revision"
  ];
  return hasExactKeys(value, keys) &&
    value.igdb_id === expected.igdbId && value.selected_title === expected.selectedTitle &&
    value.steam_app_id === expected.steamAppId &&
    value.steam_expected_title === expected.steamExpectedTitle &&
    value.research_object_revision === expected.researchObjectRevision;
}

export function isSteamBrowserHandoffPairingData(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject
): value is SteamBrowserHandoffPairingData {
  const keys = [
    "operation", "pairing_id", "pairing_token", "bridge_nonce", "expires_at",
    "capture_protocol", "research_object"
  ];
  return hasExactKeys(value, keys) &&
    value.operation === "research_report_igdb_steam_store_browser_page_pairing" &&
    typeof value.pairing_id === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.pairing_id) &&
    typeof value.pairing_token === "string" && /^[A-Za-z0-9_-]{43}$/.test(value.pairing_token) &&
    typeof value.bridge_nonce === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.bridge_nonce) &&
    typeof value.expires_at === "string" && value.expires_at.endsWith("Z") &&
    Number.isFinite(Date.parse(value.expires_at)) &&
    value.capture_protocol === "steam_store_browser_parser_capsule_v1" &&
    researchObjectMatchesSteamBinding(value.research_object, expected);
}

export function isSteamBrowserHandoffCancelData(
  value: unknown,
  expectedPairingId: string
): value is SteamBrowserHandoffCancelData {
  const keys = ["operation", "pairing_id", "cancelled", "cancel_reason"];
  return hasExactKeys(value, keys) &&
    value.operation === "research_report_igdb_steam_store_browser_page_pairing_cancel" &&
    value.pairing_id === expectedPairingId && value.cancelled === true &&
    value.cancel_reason === "user_cancelled";
}

export function isSteamPlayerFeedbackBrowserHandoffPairingData(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject
): value is SteamPlayerFeedbackBrowserHandoffPairingData {
  if (!isSteamBrowserHandoffPairingShape(value, expected)) return false;
  return value.operation ===
    "research_report_igdb_steam_store_player_feedback_browser_page_pairing";
}

export function isSteamPlayerFeedbackBrowserHandoffCancelData(
  value: unknown,
  expectedPairingId: string
): value is SteamPlayerFeedbackBrowserHandoffCancelData {
  const keys = ["operation", "pairing_id", "cancelled", "cancel_reason"];
  return hasExactKeys(value, keys) &&
    value.operation ===
      "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel" &&
    value.pairing_id === expectedPairingId && value.cancelled === true &&
    value.cancel_reason === "user_cancelled";
}

function isSteamBrowserHandoffPairingShape(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject
): value is Record<string, unknown> & SteamPlayerFeedbackBrowserHandoffPairingData {
  const keys = [
    "operation", "pairing_id", "pairing_token", "bridge_nonce", "expires_at",
    "capture_protocol", "research_object"
  ];
  return hasExactKeys(value, keys) &&
    typeof value.pairing_id === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.pairing_id) &&
    typeof value.pairing_token === "string" && /^[A-Za-z0-9_-]{43}$/.test(value.pairing_token) &&
    typeof value.bridge_nonce === "string" && /^[A-Za-z0-9_-]{22}$/.test(value.bridge_nonce) &&
    typeof value.expires_at === "string" && value.expires_at.endsWith("Z") &&
    Number.isFinite(Date.parse(value.expires_at)) &&
    value.capture_protocol === "steam_store_browser_parser_capsule_v1" &&
    researchObjectMatchesSteamBinding(value.research_object, expected);
}

export function isSelectedIgdbSteamBrowserAutomaticResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbSteamBrowserAutomaticResearchReportRunData, Mode> {
  const topKeys = [
    "operation", "research_sources", "coverage", "source_handoff",
    "rendered_markdown", "json_export", "run_metadata", "history_capture"
  ];
  const handoffKeys = [
    "method", "capture_protocol", "explicit_user_action",
    "user_completion_attestation", "backend_fetched_accepted_page",
    "challenge_automation_performed", "cookie_or_account_state_imported",
    "raw_capture_retained"
  ];
  if (!hasResultKeys(value, topKeys, mode) ||
      value.operation !== "research_report_igdb_steam_store_browser_page_run" ||
      !hasExactKeys(value.source_handoff, handoffKeys)) return false;
  const handoff = value.source_handoff;
  if (handoff.method !== "webextension_active_tab" ||
      handoff.capture_protocol !== "steam_store_browser_parser_capsule_v1" ||
      handoff.explicit_user_action !== "send_current_steam_page" ||
      handoff.user_completion_attestation !== "manual_provider_access_outside_gmi" ||
      handoff.backend_fetched_accepted_page !== false ||
      handoff.challenge_automation_performed !== false ||
      handoff.cookie_or_account_state_imported !== false ||
      handoff.raw_capture_retained !== false) return false;
  const directCandidate = {
    operation: "research_report_igdb_steam_store_profile_run",
    research_sources: value.research_sources,
    coverage: value.coverage,
    rendered_markdown: value.rendered_markdown,
    json_export: value.json_export,
    run_metadata: value.run_metadata,
    ...(mode === "bff" ? {} : { history_capture: value.history_capture })
  };
  if (!isSelectedIgdbSteamAutomaticResearchReportRunData(directCandidate, expected, mode)) {
    return false;
  }
  const steam = directCandidate.research_sources.steam_store_product_page;
  const steamRecord = directCandidate.json_export.source_records[1];
  return steam.canonical_url.endsWith("/") &&
    steamRecord.attribution.includes("explicit WebExtension action") &&
    steamRecord.reuse_note.includes("manually completed provider access outside GMI") &&
    steamRecord.reuse_note.includes("raw capsule was not retained") &&
    steamRecord.reuse_note.includes("not provider permission");
}

function isIntegerInRange(value: unknown, minimum: number, maximum: number): value is number {
  return Number.isInteger(value) && Number(value) >= minimum && Number(value) <= maximum;
}

function isExactSteamReviewsEndpoint(value: unknown, appId: number): value is string {
  if (typeof value !== "string" || value.includes("?") || value.includes("%")) return false;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "store.steampowered.com" &&
      url.port === "" && url.username === "" && url.password === "" &&
      url.search === "" && url.hash === "" && url.pathname === `/appreviews/${appId}`;
  } catch {
    return false;
  }
}

function isReviewStratumCoverage(
  value: unknown,
  language: "english" | "schinese",
  polarity: "positive" | "negative"
): value is SteamReviewStratumCoverage {
  const keys = [
    "source_type", "polarity", "received_count", "eligible_count", "projected_count",
    "duplicate_omitted_count", "unsafe_omitted_count", "short_omitted_count",
    "overlong_omitted_count", "segment_bound_omitted_count",
    "steam_purchase_projected_count", "received_for_free_projected_count",
    "early_access_projected_count", "oldest_projected_at", "newest_projected_at"
  ];
  const expectedType = language === "english"
    ? `steam_user_reviews_recent_english_${polarity}`
    : `steam_user_reviews_recent_simplified_chinese_${polarity}`;
  if (!hasExactKeys(value, keys) ||
      value.source_type !== expectedType || value.polarity !== polarity ||
      !isIntegerInRange(value.received_count, 0, 20) ||
      !isIntegerInRange(value.eligible_count, 0, 20) ||
      !isIntegerInRange(value.projected_count, 0, 4)) return false;
  const boundedTwenty = [
    value.duplicate_omitted_count, value.unsafe_omitted_count,
    value.short_omitted_count, value.overlong_omitted_count,
    value.segment_bound_omitted_count
  ];
  const boundedFour = [
    value.steam_purchase_projected_count, value.received_for_free_projected_count,
    value.early_access_projected_count
  ];
  if (!boundedTwenty.every((item) => isIntegerInRange(item, 0, 20)) ||
      !boundedFour.every((item) => isIntegerInRange(item, 0, 4)) ||
      value.eligible_count < value.projected_count) return false;
  const timestamps = [value.oldest_projected_at, value.newest_projected_at];
  return timestamps.every((item) => item === null || isUtcTimestamp(item)) &&
    ((value.projected_count === 0 && timestamps.every((item) => item === null)) ||
      (value.projected_count > 0 && timestamps.every((item) => typeof item === "string")));
}

function isReviewPairCoverage(
  value: unknown,
  language: "english" | "schinese"
): value is SteamReviewLanguagePairCoverage {
  const keys = ["language_code", "display_language", "status", "strata"];
  if (!hasExactKeys(value, keys) ||
      value.language_code !== language ||
      value.display_language !== (language === "english" ? "English" : "Simplified Chinese") ||
      !["collected", "source_unavailable"].includes(String(value.status)) ||
      !Array.isArray(value.strata)) return false;
  if (value.status === "source_unavailable") return value.strata.length === 0;
  return value.strata.length === 2 &&
    isReviewStratumCoverage(value.strata[0], language, "positive") &&
    isReviewStratumCoverage(value.strata[1], language, "negative");
}

function isPlayerFeedbackCoverage(
  value: unknown
): value is LimitedBilingualPlayerFeedbackCoverage {
  const keys = [
    "report_label", "source_count", "collected_dimensions", "not_collected_dimensions",
    "independent_triangulation", "player_feedback"
  ];
  const playerKeys = [
    "method", "maximum_received_count", "maximum_projected_count", "representative",
    "prevalence_estimate", "language_is_market_proxy", "raw_review_retained",
    "language_pairs"
  ];
  if (!hasExactKeys(value, keys) ||
      value.report_label !== "Limited bilingual player-feedback research report" ||
      ![2, 4, 6].includes(Number(value.source_count)) ||
      value.independent_triangulation !== false ||
      !isStringArray(value.collected_dimensions) ||
      !arraysEqual(value.not_collected_dimensions as string[], [
        "competitor_context", "recent_official_developments", "commercial_market_context"
      ]) || !hasExactKeys(value.player_feedback, playerKeys)) return false;
  const feedback = value.player_feedback;
  if (feedback.method !== "steam_user_reviews_recent_bilingual_strata" ||
      feedback.maximum_received_count !== 80 || feedback.maximum_projected_count !== 16 ||
      feedback.representative !== false || feedback.prevalence_estimate !== false ||
      feedback.language_is_market_proxy !== false || feedback.raw_review_retained !== false ||
      !Array.isArray(feedback.language_pairs) || feedback.language_pairs.length !== 2 ||
      !isReviewPairCoverage(feedback.language_pairs[0], "english") ||
      !isReviewPairCoverage(feedback.language_pairs[1], "schinese")) return false;
  const expectedCollected = [
    "identity_and_profile_metadata", "official_product_description",
    ...(feedback.language_pairs[0].status === "collected" ? ["player_feedback_english"] : []),
    ...(feedback.language_pairs[1].status === "collected" ? ["player_feedback_simplified_chinese"] : [])
  ];
  const expectedSourceCount = 2 + feedback.language_pairs.reduce(
    (total, pair) => total + pair.strata.length, 0
  );
  return arraysEqual(value.collected_dimensions, expectedCollected) &&
    value.source_count === expectedSourceCount;
}

function isPlayerFeedbackResearchSources(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject
): value is SelectedIgdbSteamPlayerFeedbackResearchSources {
  const keys = ["igdb_game_profile", "steam_store_product_page", "steam_user_reviews"];
  const reviewKeys = [
    "provider", "steam_app_id", "method", "endpoint", "filter", "purchase_type",
    "language_codes", "raw_review_retained"
  ];
  if (!hasExactKeys(value, keys) ||
      !hasExactKeys(value.igdb_game_profile, ["provider", "source_game_id", "title"]) ||
      !hasExactKeys(value.steam_store_product_page, [
        "provider", "steam_app_id", "title", "canonical_url"
      ]) || !hasExactKeys(value.steam_user_reviews, reviewKeys)) return false;
  const igdb = value.igdb_game_profile;
  const steam = value.steam_store_product_page;
  const reviews = value.steam_user_reviews;
  return igdb.provider === "igdb" && igdb.source_game_id === expected.igdbId &&
    igdb.title === expected.selectedTitle && steam.provider === "steam_store" &&
    steam.steam_app_id === expected.steamAppId && steam.title === expected.steamExpectedTitle &&
    typeof steam.canonical_url === "string" &&
    isExactSteamStoreAppUrl(steam.canonical_url, expected.steamAppId) &&
    reviews.provider === "steam_user_reviews" && reviews.steam_app_id === expected.steamAppId &&
    reviews.method === "get_list" && isExactSteamReviewsEndpoint(reviews.endpoint, expected.steamAppId) &&
    reviews.filter === "recent" && reviews.purchase_type === "all" &&
    arraysEqual(reviews.language_codes as string[], ["english", "schinese"]) &&
    reviews.raw_review_retained === false;
}

function isPlayerFeedbackRunData(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject,
  operation: "research_report_igdb_steam_store_player_feedback_run" |
    "research_report_igdb_steam_store_player_feedback_browser_page_run",
  mode?: ReportWireMode
): boolean {
  const browser = operation.endsWith("browser_page_run");
  const topKeys = browser
    ? ["operation", "research_sources", "coverage", "source_handoff", "rendered_markdown", "json_export", "run_metadata", "history_capture"]
    : ["operation", "research_sources", "coverage", "rendered_markdown", "json_export", "run_metadata", "history_capture"];
  if (!hasResultKeys(value, topKeys, mode) ||
      value.operation !== operation || !isPlayerFeedbackResearchSources(value.research_sources, expected) ||
      !isPlayerFeedbackCoverage(value.coverage) || !isNonEmptyString(value.rendered_markdown) ||
      !isAutomaticResearchReportExport(value.json_export) ||
      !isRunMetadata(value.run_metadata) ||
      !(mode === "bff" || isHistoryCaptureStatus(value.history_capture))) return false;
  const report = value.json_export;
  if (report.research_object.canonical_source !== "IGDB" ||
      report.research_object.canonical_source_id !== String(expected.igdbId) ||
      report.research_object.title !== expected.selectedTitle ||
      report.research_object.revision !== expected.researchObjectRevision ||
      report.source_records.length !== value.coverage.source_count ||
      value.rendered_markdown !== report.markdown || !runMetadataMatchesReport(value.run_metadata, report) ||
      !value.rendered_markdown.includes("Limited bilingual player-feedback research report")) return false;
  const expectedTypes = ["igdb_game_profile", "steam_store_app_page"];
  for (const pair of value.coverage.player_feedback.language_pairs) {
    for (const stratum of pair.strata) expectedTypes.push(stratum.source_type);
  }
  if (!arraysEqual(report.source_records.map((record) => record.source_type), expectedTypes)) return false;
  if (browser) {
    const candidate = value as Record<string, unknown>;
    const handoff = candidate.source_handoff;
    return isSteamBrowserSourceHandoff(handoff);
  }
  return true;
}

function isSteamBrowserSourceHandoff(value: unknown): value is SteamBrowserSourceHandoff {
  const keys = [
    "method", "capture_protocol", "explicit_user_action", "user_completion_attestation",
    "backend_fetched_accepted_page", "challenge_automation_performed",
    "cookie_or_account_state_imported", "raw_capture_retained"
  ];
  return hasExactKeys(value, keys) &&
    value.method === "webextension_active_tab" &&
    value.capture_protocol === "steam_store_browser_parser_capsule_v1" &&
    value.explicit_user_action === "send_current_steam_page" &&
    value.user_completion_attestation === "manual_provider_access_outside_gmi" &&
    value.backend_fetched_accepted_page === false &&
    value.challenge_automation_performed === false &&
    value.cookie_or_account_state_imported === false && value.raw_capture_retained === false;
}

export function isSelectedIgdbSteamPlayerFeedbackResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbSteamPlayerFeedbackResearchReportRunData, Mode> {
  return isPlayerFeedbackRunData(
    value, expected, "research_report_igdb_steam_store_player_feedback_run", mode
  );
}

export function isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData<Mode extends ReportWireMode = "filesystem">(
  value: unknown,
  expected: SelectedIgdbSteamAutomaticReportResearchObject,
  mode?: Mode
): value is ReportForMode<SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, Mode> {
  return isPlayerFeedbackRunData(
    value, expected,
    "research_report_igdb_steam_store_player_feedback_browser_page_run", mode
  );
}

export function resolveAutomaticReportEvidence(
  report: AutomaticResearchReportExport,
  claimId: string
): {
  claim: AutomaticReportClaim;
  audit: AutomaticReportAuditRow;
  facts: AutomaticReportStructuredFact[];
  sources: AutomaticReportSourceRecord[];
} | null {
  const claim = report.report_claims.find((item) => item.claim_id === claimId);
  const audit = report.claim_evidence_audit.find((item) => item.claim_id === claimId);
  if (!claim || !audit) return null;
  const facts = audit.resolved_fact_ids.map((factId) => report.structured_facts.find((fact) => fact.fact_id === factId));
  if (facts.some((fact) => fact === undefined)) return null;
  const sourceIds: string[] = [];
  for (const fact of facts) {
    for (const reference of fact?.source_references ?? []) {
      if (!sourceIds.includes(reference.source_id)) sourceIds.push(reference.source_id);
    }
  }
  const sources = sourceIds.map((sourceId) => report.source_records.find((source) => source.source_id === sourceId));
  if (sources.some((source) => source === undefined)) return null;
  return {
    claim,
    audit,
    facts: facts as AutomaticReportStructuredFact[],
    sources: sources as AutomaticReportSourceRecord[]
  };
}
