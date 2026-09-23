import {
  AUTOMATIC_REPORT_SECTION_IDS,
  isPublishedAutomaticReportJson,
  type AutomaticReportProviderMetadata,
  type AutomaticReportSectionStatus,
  type AutomaticReportSourceFamily,
  type AutomaticResearchReportExport,
  type SelectedIgdbWikidataResearchReportJsonExport
} from "./automaticResearchReport";
import type { ItadPriceSnapshotExport } from "./itadPriceSnapshot";
import type { OpenCriticExport } from "./opencriticEvidence";

export type AutomaticReportHistoryOperation =
  | "research_report_igdb_game_profile_run"
  | "research_report_wikidata_game_profile_run"
  | "research_report_igdb_wikidata_game_profile_run"
  | "research_report_igdb_steam_store_profile_run"
  | "research_report_igdb_steam_store_browser_page_run"
  | "research_report_igdb_steam_store_player_feedback_run"
  | "research_report_igdb_steam_store_player_feedback_browser_page_run"
  | "research_report_igdb_itad_price_snapshot_run"
  | "research_report_igdb_opencritic_critic_evidence_run";

export type AutomaticReportFamily =
  | "igdb_game_profile"
  | "wikidata_game_profile"
  | "igdb_wikidata_game_profile"
  | "igdb_steam_store_profile"
  | "igdb_steam_store_browser_profile"
  | "igdb_steam_player_feedback"
  | "igdb_steam_player_feedback_browser"
  | "igdb_itad_price_snapshot"
  | "igdb_opencritic_critic_evidence";

export type PublishedAutomaticReportJson =
  | AutomaticResearchReportExport
  | SelectedIgdbWikidataResearchReportJsonExport
  | ItadPriceSnapshotExport
  | OpenCriticExport;

export const AUTOMATIC_REPORT_OPERATION_FAMILY: Readonly<
  Record<AutomaticReportHistoryOperation, AutomaticReportFamily>
> = {
  research_report_igdb_game_profile_run: "igdb_game_profile",
  research_report_igdb_itad_price_snapshot_run: "igdb_itad_price_snapshot",
  research_report_igdb_opencritic_critic_evidence_run: "igdb_opencritic_critic_evidence",
  research_report_wikidata_game_profile_run: "wikidata_game_profile",
  research_report_igdb_wikidata_game_profile_run: "igdb_wikidata_game_profile",
  research_report_igdb_steam_store_profile_run: "igdb_steam_store_profile",
  research_report_igdb_steam_store_browser_page_run:
    "igdb_steam_store_browser_profile",
  research_report_igdb_steam_store_player_feedback_run:
    "igdb_steam_player_feedback",
  research_report_igdb_steam_store_player_feedback_browser_page_run:
    "igdb_steam_player_feedback_browser"
};

const BROWSER_ASSISTED_HISTORY_OPERATIONS = new Set<AutomaticReportHistoryOperation>([
  "research_report_igdb_steam_store_browser_page_run",
  "research_report_igdb_steam_store_player_feedback_browser_page_run"
]);

export const AUTOMATIC_REPORT_FAMILY_LABELS: Readonly<
  Record<AutomaticReportFamily, string>
> = {
  igdb_game_profile: "IGDB game profile",
  igdb_itad_price_snapshot: "IGDB + ITAD price snapshot",
  igdb_opencritic_critic_evidence: "IGDB + OpenCritic professional critic evidence",
  wikidata_game_profile: "Wikidata game profile",
  igdb_wikidata_game_profile: "IGDB + Wikidata conflict-aware profile",
  igdb_steam_store_profile: "IGDB + Steam Store profile",
  igdb_steam_store_browser_profile:
    "Browser-assisted IGDB + Steam Store profile",
  igdb_steam_player_feedback: "IGDB + Steam bilingual player feedback",
  igdb_steam_player_feedback_browser:
    "Browser-assisted IGDB + Steam bilingual player feedback"
};

export interface AutomaticReportHistoryResearchObject {
  research_object_id: string;
  title: string;
}

export interface AutomaticReportHistoryLineageSummary {
  root_report_id: string;
  parent_report_id: string | null;
  generation_number: number;
}

export interface AutomaticReportHistorySummary {
  report_id: string;
  generation_operation: AutomaticReportHistoryOperation;
  report_family: AutomaticReportFamily;
  saved_at: string;
  generated_at: string;
  research_object: AutomaticReportHistoryResearchObject;
  lineage: AutomaticReportHistoryLineageSummary;
}

export interface AutomaticReportHistoryListRetention {
  policy: "global_latest_five";
  limit: 5;
  active_count: number;
}

export interface AutomaticReportHistoryListData {
  operation: "research_report_history_list";
  reports: AutomaticReportHistorySummary[];
  retention: AutomaticReportHistoryListRetention;
  cleanup_pending: boolean;
}

export interface AutomaticReportHistoryLineage
  extends AutomaticReportHistoryLineageSummary {
  refinement_kind: "initial" | "rerun_same_scope";
  refinement_note: string | null;
}

export interface AutomaticReportHistoryRetention {
  policy: "global_latest_five";
  limit: 5;
  automatic_ttl: false;
  application_layer_encryption: false;
  secure_erase_guaranteed: false;
  deletion_mode: "best_effort_filesystem_delete";
}

export interface AutomaticReportHistorySourceSummary {
  source_id: string;
  source_family: AutomaticReportSourceFamily;
  source_type: string;
  provider_source_id: string;
  language: string | null;
  platform: string | null;
  region: string | null;
}

export interface AutomaticReportSectionStatusSummary {
  available: number;
  insufficient_evidence: number;
  not_collected: number;
  source_unavailable: number;
  conflicting_sources: number;
}

interface IgdbOperationMetadata {
  report_family: "igdb_game_profile";
  igdb_source_id: string;
  browser_assisted: false;
}

interface WikidataOperationMetadata {
  report_family: "wikidata_game_profile";
  wikidata_qid: string;
  selected_match_id: string;
  aggregation_revision: string;
  selection_revision: number;
  browser_assisted: false;
}

interface CombinedOperationMetadata {
  report_family: "igdb_wikidata_game_profile";
  selected_match_id: string;
  aggregation_revision: string;
  selection_revision: number;
  igdb_source_id: string | null;
  wikidata_qid: string | null;
  requested_source_count: 2;
  collected_source_count: 1 | 2;
  publication_mode: "combined" | "igdb_partial" | "wikidata_partial";
  conflict_group_count: number;
  browser_assisted: false;
}

interface SteamStoreOperationMetadata {
  report_family: "igdb_steam_store_profile" | "igdb_steam_store_browser_profile";
  igdb_source_id: string;
  steam_app_id: number;
  steam_expected_title: string;
  requested_source_count: 2;
  collected_source_count: 2;
  browser_assisted: boolean;
}

export type AutomaticReportPairStatus = "collected" | "source_unavailable";

interface PlayerFeedbackOperationMetadata {
  report_family:
    | "igdb_steam_player_feedback"
    | "igdb_steam_player_feedback_browser";
  igdb_source_id: string;
  steam_app_id: number;
  steam_expected_title: string;
  requested_language_pair_count: 2;
  collected_language_pair_count: number;
  collected_source_count: 2 | 4 | 6;
  english_status: AutomaticReportPairStatus;
  simplified_chinese_status: AutomaticReportPairStatus;
  browser_assisted: boolean;
}

export type AutomaticReportSafeOperationMetadata =
  | IgdbOperationMetadata
  | WikidataOperationMetadata
  | CombinedOperationMetadata
  | SteamStoreOperationMetadata
  | PlayerFeedbackOperationMetadata;

export interface AutomaticReportHistoryMetadata {
  public_schema_version: "automatic_research_report_v1";
  report_contract_version: "general_game_report_v1";
  outer_schema_version:
    | "selected_igdb_wikidata_research_report_v1"
    | null;
  sources: AutomaticReportHistorySourceSummary[];
  section_statuses: AutomaticReportSectionStatusSummary;
  provider: AutomaticReportProviderMetadata;
  operation_metadata: AutomaticReportSafeOperationMetadata;
  lineage: AutomaticReportHistoryLineage;
  retention: AutomaticReportHistoryRetention;
}

export interface AutomaticReportRegenerationEligibility {
  status: "available" | "legacy_unavailable" | "cleanup_pending";
  execution_kind: "direct" | "browser_assisted" | null;
}

export interface AutomaticReportHistoryReadData {
  operation: "research_report_history_read";
  history: AutomaticReportHistorySummary;
  rendered_markdown: string;
  json_export: PublishedAutomaticReportJson;
  metadata: AutomaticReportHistoryMetadata;
  regeneration_eligibility: AutomaticReportRegenerationEligibility;
  cleanup_pending: boolean;
}

export interface AutomaticReportHistoryDeleteData {
  operation: "research_report_history_delete";
  report_id: string;
  deleted: true;
  cleanup_pending: boolean;
}

const REPORT_ID = /^report-[0-9a-f]{12}$/;
const GAME_ID = /^game-[0-9a-f]{12}$/;
const SOURCE_ID = /^src-[0-9a-f]{12}$/;
const IGDB_ID = /^[1-9][0-9]{0,19}$/;
const WIKIDATA_QID = /^Q[1-9][0-9]{0,19}$/;
const MATCH_ID = /^gim-[0-9a-f]{12}$/;
const AGGREGATION_REVISION = /^agr-[0-9a-f]{12}$/;
const UTC_TIMESTAMP =
  /^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?Z$/;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const hasExactKeys = (
  value: unknown,
  keys: readonly string[]
): value is Record<string, unknown> =>
  isRecord(value) && Object.keys(value).length === keys.length &&
  keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
const isNonEmptyBoundedString = (value: unknown, maximum: number): value is string =>
  typeof value === "string" && value.length > 0 && value.length <= maximum;
const isNullableBoundedString = (value: unknown, maximum: number): boolean =>
  value === null || isNonEmptyBoundedString(value, maximum);
const isIntegerInRange = (value: unknown, minimum: number, maximum: number): value is number =>
  Number.isInteger(value) && Number(value) >= minimum && Number(value) <= maximum;
const arraysEqual = <T>(left: readonly T[], right: readonly T[]): boolean =>
  left.length === right.length && left.every((value, index) => value === right[index]);

export function isAutomaticReportHistoryUtcTimestamp(value: unknown): value is string {
  if (typeof value !== "string" || !UTC_TIMESTAMP.test(value)) return false;
  const epoch = Date.parse(value);
  if (!Number.isFinite(epoch)) return false;
  const canonical = new Date(epoch).toISOString();
  return canonical.slice(0, 19) === value.slice(0, 19);
}

function utcTimestampSortKey(value: string): string {
  const withoutZulu = value.slice(0, -1);
  const separator = withoutZulu.indexOf(".");
  return separator === -1
    ? `${withoutZulu}.000000Z`
    : `${withoutZulu.slice(0, separator)}.${withoutZulu.slice(separator + 1).padEnd(6, "0")}Z`;
}

function isValidUtf16(value: string): boolean {
  for (let index = 0; index < value.length; index += 1) {
    const unit = value.charCodeAt(index);
    if (unit >= 0xd800 && unit <= 0xdbff) {
      const next = value.charCodeAt(index + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return false;
      index += 1;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function isStoredMarkdown(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && value.length <= 1_048_576 &&
    !value.startsWith("\ufeff") && !value.includes("\r") && value.endsWith("\n") &&
    isValidUtf16(value);
}

function isOperation(value: unknown): value is AutomaticReportHistoryOperation {
  return typeof value === "string" && value !== "research_report_igdb_itad_price_snapshot_run" &&
    value !== "research_report_igdb_opencritic_critic_evidence_run" &&
    Object.prototype.hasOwnProperty.call(AUTOMATIC_REPORT_OPERATION_FAMILY, value);
}

function isLineageSummary(
  value: unknown,
  reportId: string
): value is AutomaticReportHistoryLineageSummary {
  if (!hasExactKeys(value, [
    "root_report_id", "parent_report_id", "generation_number"
  ]) || typeof value.root_report_id !== "string" ||
      !REPORT_ID.test(value.root_report_id) ||
      !(value.parent_report_id === null ||
        (typeof value.parent_report_id === "string" &&
         REPORT_ID.test(value.parent_report_id))) ||
      !isIntegerInRange(value.generation_number, 0, 1_000_000)) return false;
  return value.generation_number === 0
    ? value.parent_report_id === null && value.root_report_id === reportId
    : value.parent_report_id !== null && value.parent_report_id !== reportId;
}

function isHistorySummary(value: unknown): value is AutomaticReportHistorySummary {
  if (!hasExactKeys(value, [
    "report_id", "generation_operation", "report_family", "saved_at",
    "generated_at", "research_object", "lineage"
  ]) || typeof value.report_id !== "string" || !REPORT_ID.test(value.report_id) ||
      !isOperation(value.generation_operation) ||
      value.report_family !==
        AUTOMATIC_REPORT_OPERATION_FAMILY[value.generation_operation] ||
      !isAutomaticReportHistoryUtcTimestamp(value.saved_at) ||
      !isAutomaticReportHistoryUtcTimestamp(value.generated_at) ||
      !hasExactKeys(value.research_object, ["research_object_id", "title"]) ||
      typeof value.research_object.research_object_id !== "string" ||
      !GAME_ID.test(value.research_object.research_object_id) ||
      !isNonEmptyBoundedString(value.research_object.title, 200)) return false;
  return isLineageSummary(value.lineage, value.report_id);
}

function isListRetention(
  value: unknown,
  activeCount: number
): value is AutomaticReportHistoryListRetention {
  return hasExactKeys(value, ["policy", "limit", "active_count"]) &&
    value.policy === "global_latest_five" && value.limit === 5 &&
    value.active_count === activeCount;
}

export function isAutomaticReportHistoryListData(
  value: unknown
): value is AutomaticReportHistoryListData {
  if (!hasExactKeys(value, [
    "operation", "reports", "retention", "cleanup_pending"
  ]) || value.operation !== "research_report_history_list" ||
      !Array.isArray(value.reports) || value.reports.length > 5 ||
      !value.reports.every(isHistorySummary) ||
      typeof value.cleanup_pending !== "boolean" ||
      !isListRetention(value.retention, value.reports.length)) return false;
  const ids = value.reports.map((report) => report.report_id);
  if (new Set(ids).size !== ids.length) return false;
  const reports = value.reports;
  return reports.every((report, index) => {
    if (index === 0) return true;
    const prior = reports[index - 1];
    const priorSavedAt = utcTimestampSortKey(prior.saved_at);
    const reportSavedAt = utcTimestampSortKey(report.saved_at);
    return priorSavedAt > reportSavedAt ||
      (priorSavedAt === reportSavedAt && prior.report_id < report.report_id);
  });
}

function isSourceSummary(value: unknown): value is AutomaticReportHistorySourceSummary {
  return hasExactKeys(value, [
    "source_id", "source_family", "source_type", "provider_source_id",
    "language", "platform", "region"
  ]) && typeof value.source_id === "string" && SOURCE_ID.test(value.source_id) &&
    [
      "identity_official_metadata", "official_product_page", "official_announcement",
      "player_feedback", "competitor_context", "analyst_supplied"
    ].includes(String(value.source_family)) &&
    isNonEmptyBoundedString(value.source_type, 100) &&
    isNonEmptyBoundedString(value.provider_source_id, 200) &&
    isNullableBoundedString(value.language, 50) &&
    isNullableBoundedString(value.platform, 100) &&
    isNullableBoundedString(value.region, 100);
}

function sourcesMatch(
  sources: AutomaticReportHistorySourceSummary[],
  report: AutomaticResearchReportExport
): boolean {
  return sources.length === report.source_records.length &&
    sources.every((source, index) => {
      const record = report.source_records[index];
      return source.source_id === record.source_id &&
        source.source_family === record.source_family &&
        source.source_type === record.source_type &&
        source.provider_source_id === record.provider_source_id &&
        source.language === record.language && source.platform === record.platform &&
        source.region === record.region;
    });
}

function isSectionStatuses(
  value: unknown,
  report: AutomaticResearchReportExport
): value is AutomaticReportSectionStatusSummary {
  if (!hasExactKeys(value, [
    "available", "insufficient_evidence", "not_collected",
    "source_unavailable", "conflicting_sources"
  ])) return false;
  const statuses: AutomaticReportSectionStatus[] = [
    "available", "insufficient_evidence", "not_collected",
    "source_unavailable", "conflicting_sources"
  ];
  return statuses.every((status) =>
    isIntegerInRange(value[status], 0, 12) &&
    value[status] === report.sections.filter((section) => section.status === status).length
  ) && report.sections.length === AUTOMATIC_REPORT_SECTION_IDS.length;
}

function isProviderSummary(
  value: unknown,
  report: AutomaticResearchReportExport
): value is AutomaticReportProviderMetadata {
  if (!hasExactKeys(value, [
    "provider", "mode", "extractor_model", "extractor_prompt_version",
    "synthesizer_model", "synthesizer_prompt_version", "provider_call_count"
  ])) return false;
  const provider = report.provider_metadata;
  return value.provider === provider.provider && value.mode === provider.mode &&
    value.extractor_model === provider.extractor_model &&
    value.extractor_prompt_version === provider.extractor_prompt_version &&
    value.synthesizer_model === provider.synthesizer_model &&
    value.synthesizer_prompt_version === provider.synthesizer_prompt_version &&
    value.provider_call_count === provider.provider_call_count;
}

function isPositiveId(value: unknown): value is string {
  return typeof value === "string" && IGDB_ID.test(value);
}

function hasSourceId(report: AutomaticResearchReportExport, sourceId: string): boolean {
  return report.source_records.some((record) => record.provider_source_id === sourceId);
}

function isOperationMetadata(
  value: unknown,
  family: AutomaticReportFamily,
  report: AutomaticResearchReportExport,
  published: PublishedAutomaticReportJson
): value is AutomaticReportSafeOperationMetadata {
  if (!isRecord(value) || value.report_family !== family) return false;
  if (family === "igdb_game_profile") {
    return hasExactKeys(value, ["report_family", "igdb_source_id", "browser_assisted"]) &&
      isPositiveId(value.igdb_source_id) && value.browser_assisted === false &&
      hasSourceId(report, value.igdb_source_id);
  }
  if (family === "wikidata_game_profile") {
    return hasExactKeys(value, [
      "report_family", "wikidata_qid", "selected_match_id",
      "aggregation_revision", "selection_revision", "browser_assisted"
    ]) && typeof value.wikidata_qid === "string" &&
      WIKIDATA_QID.test(value.wikidata_qid) &&
      typeof value.selected_match_id === "string" && MATCH_ID.test(value.selected_match_id) &&
      typeof value.aggregation_revision === "string" &&
      AGGREGATION_REVISION.test(value.aggregation_revision) &&
      isIntegerInRange(value.selection_revision, 1, Number.MAX_SAFE_INTEGER) &&
      value.browser_assisted === false && hasSourceId(report, value.wikidata_qid);
  }
  if (family === "igdb_wikidata_game_profile") {
    if (published.schema_version !== "selected_igdb_wikidata_research_report_v1" ||
        !hasExactKeys(value, [
          "report_family", "selected_match_id", "aggregation_revision",
          "selection_revision", "igdb_source_id", "wikidata_qid",
          "requested_source_count", "collected_source_count", "publication_mode",
          "conflict_group_count", "browser_assisted"
        ]) || typeof value.selected_match_id !== "string" ||
        !MATCH_ID.test(value.selected_match_id) ||
        typeof value.aggregation_revision !== "string" ||
        !AGGREGATION_REVISION.test(value.aggregation_revision) ||
        !isIntegerInRange(value.selection_revision, 1, Number.MAX_SAFE_INTEGER) ||
        !(value.igdb_source_id === null || isPositiveId(value.igdb_source_id)) ||
        !(value.wikidata_qid === null ||
          (typeof value.wikidata_qid === "string" && WIKIDATA_QID.test(value.wikidata_qid))) ||
        value.requested_source_count !== 2 ||
        ![1, 2].includes(Number(value.collected_source_count)) ||
        !["combined", "igdb_partial", "wikidata_partial"].includes(
          String(value.publication_mode)
        ) || !isIntegerInRange(value.conflict_group_count, 0, 3) ||
        value.browser_assisted !== false) return false;
    const outer = published;
    const sourceIds = [value.igdb_source_id, value.wikidata_qid]
      .filter((item): item is string => typeof item === "string");
    const expectedPresence = value.publication_mode === "combined"
      ? [true, true]
      : value.publication_mode === "igdb_partial" ? [true, false] : [false, true];
    return sourceIds.length === value.collected_source_count &&
      expectedPresence[0] === (value.igdb_source_id !== null) &&
      expectedPresence[1] === (value.wikidata_qid !== null) &&
      sourceIds.every((sourceId) => hasSourceId(report, sourceId)) &&
      value.selected_match_id === outer.selection_binding.selected_match_id &&
      value.aggregation_revision === outer.selection_binding.aggregation_revision &&
      value.selection_revision === outer.selection_binding.selection_revision &&
      value.requested_source_count === outer.source_coverage.requested_source_count &&
      value.collected_source_count === outer.source_coverage.collected_source_count &&
      value.publication_mode === outer.source_coverage.publication_mode &&
      value.conflict_group_count === outer.conflict_groups.length;
  }
  if (family === "igdb_steam_store_profile" ||
      family === "igdb_steam_store_browser_profile") {
    const browser = family === "igdb_steam_store_browser_profile";
    return hasExactKeys(value, [
      "report_family", "igdb_source_id", "steam_app_id", "steam_expected_title",
      "requested_source_count", "collected_source_count", "browser_assisted"
    ]) && isPositiveId(value.igdb_source_id) &&
      isIntegerInRange(value.steam_app_id, 1, 4_294_967_295) &&
      isNonEmptyBoundedString(value.steam_expected_title, 200) &&
      value.requested_source_count === 2 && value.collected_source_count === 2 &&
      value.browser_assisted === browser &&
      hasSourceId(report, value.igdb_source_id) &&
      hasSourceId(report, String(value.steam_app_id));
  }
  const browser = family === "igdb_steam_player_feedback_browser";
  if (!hasExactKeys(value, [
    "report_family", "igdb_source_id", "steam_app_id", "steam_expected_title",
    "requested_language_pair_count", "collected_language_pair_count",
    "collected_source_count", "english_status", "simplified_chinese_status",
    "browser_assisted"
  ]) || !isPositiveId(value.igdb_source_id) ||
      !isIntegerInRange(value.steam_app_id, 1, 4_294_967_295) ||
      !isNonEmptyBoundedString(value.steam_expected_title, 200) ||
      value.requested_language_pair_count !== 2 ||
      !isIntegerInRange(value.collected_language_pair_count, 0, 2) ||
      ![2, 4, 6].includes(Number(value.collected_source_count)) ||
      !["collected", "source_unavailable"].includes(String(value.english_status)) ||
      !["collected", "source_unavailable"].includes(
        String(value.simplified_chinese_status)
      ) || value.browser_assisted !== browser ||
      !hasSourceId(report, value.igdb_source_id) ||
      !hasSourceId(report, String(value.steam_app_id))) return false;
  const collectedPairs = Number(value.english_status === "collected") +
    Number(value.simplified_chinese_status === "collected");
  return value.collected_language_pair_count === collectedPairs &&
    value.collected_source_count === 2 + collectedPairs * 2;
}

function isDetailedLineage(
  value: unknown,
  history: AutomaticReportHistorySummary
): value is AutomaticReportHistoryLineage {
  if (!hasExactKeys(value, [
    "refinement_kind", "refinement_note", "root_report_id",
    "parent_report_id", "generation_number"
  ]) || !["initial", "rerun_same_scope"].includes(String(value.refinement_kind)) ||
      !(value.refinement_note === null ||
        isNonEmptyBoundedString(value.refinement_note, 500)) ||
      value.root_report_id !== history.lineage.root_report_id ||
      value.parent_report_id !== history.lineage.parent_report_id ||
      value.generation_number !== history.lineage.generation_number) return false;
  return value.refinement_kind === "initial"
    ? value.refinement_note === null && value.parent_report_id === null &&
      value.root_report_id === history.report_id && value.generation_number === 0
    : value.parent_report_id !== null && value.parent_report_id !== history.report_id &&
      Number(value.generation_number) >= 1;
}

function isRetention(value: unknown): value is AutomaticReportHistoryRetention {
  return hasExactKeys(value, [
    "policy", "limit", "automatic_ttl", "application_layer_encryption",
    "secure_erase_guaranteed", "deletion_mode"
  ]) && value.policy === "global_latest_five" && value.limit === 5 &&
    value.automatic_ttl === false && value.application_layer_encryption === false &&
    value.secure_erase_guaranteed === false &&
    value.deletion_mode === "best_effort_filesystem_delete";
}

function isMetadata(
  value: unknown,
  history: AutomaticReportHistorySummary,
  published: PublishedAutomaticReportJson,
  report: AutomaticResearchReportExport
): value is AutomaticReportHistoryMetadata {
  if (!hasExactKeys(value, [
    "public_schema_version", "report_contract_version", "outer_schema_version",
    "sources", "section_statuses", "provider", "operation_metadata",
    "lineage", "retention"
  ]) || value.public_schema_version !== report.schema_version ||
      value.report_contract_version !== report.report_contract_version ||
      value.outer_schema_version !==
        (published.schema_version === "selected_igdb_wikidata_research_report_v1"
          ? published.schema_version : null) ||
      !Array.isArray(value.sources) || value.sources.length < 1 ||
      value.sources.length > 12 || !value.sources.every(isSourceSummary) ||
      !sourcesMatch(value.sources, report) ||
      !isSectionStatuses(value.section_statuses, report) ||
      !isProviderSummary(value.provider, report) ||
      !isOperationMetadata(
        value.operation_metadata,
        history.report_family,
        report,
        published
      ) || !isDetailedLineage(value.lineage, history) ||
      !isRetention(value.retention)) return false;
  return value.operation_metadata.report_family === history.report_family;
}

function isRegenerationEligibility(
  value: unknown,
  cleanupPending: boolean
): value is AutomaticReportRegenerationEligibility {
  if (!hasExactKeys(value, ["status", "execution_kind"])) return false;
  if (cleanupPending) {
    return value.status === "cleanup_pending" && value.execution_kind === null;
  }
  return value.status === "legacy_unavailable"
    ? value.execution_kind === null
    : value.status === "available" &&
      ["direct", "browser_assisted"].includes(String(value.execution_kind));
}

export function isAutomaticReportHistoryReadData(
  value: unknown
): value is AutomaticReportHistoryReadData {
  if (!hasExactKeys(value, [
    "operation", "history", "rendered_markdown", "json_export",
    "metadata", "regeneration_eligibility", "cleanup_pending"
  ]) || value.operation !== "research_report_history_read" ||
      !isHistorySummary(value.history) || !isStoredMarkdown(value.rendered_markdown) ||
      !isPublishedAutomaticReportJson(value.json_export) ||
      typeof value.cleanup_pending !== "boolean" ||
      !isRegenerationEligibility(
        value.regeneration_eligibility, value.cleanup_pending
      )) return false;
  const expectedExecutionKind = BROWSER_ASSISTED_HISTORY_OPERATIONS.has(
    value.history.generation_operation
  ) ? "browser_assisted" : "direct";
  if (value.regeneration_eligibility.status === "available" &&
      value.regeneration_eligibility.execution_kind !== expectedExecutionKind) {
    return false;
  }
  const published = value.json_export;
  const combined = published.schema_version ===
    "selected_igdb_wikidata_research_report_v1";
  if (combined !== (value.history.report_family === "igdb_wikidata_game_profile")) {
    return false;
  }
  if (published.schema_version === "selected_igdb_itad_price_snapshot_v1" ||
      published.schema_version === "selected_igdb_opencritic_critic_evidence_v1") return false;
  const report = published.schema_version === "automatic_research_report_v1" ? published : published.report;
  if (value.rendered_markdown !== published.markdown ||
      value.history.report_id !== report.report_id ||
      value.history.generated_at !== report.generated_at ||
      value.history.research_object.research_object_id !==
        report.research_object.research_object_id ||
      value.history.research_object.title !== report.research_object.title ||
      !isMetadata(value.metadata, value.history, published, report)) return false;
  if (combined && (
    published.selection_binding.selected_title !== value.history.research_object.title ||
    published.report.report_id !== value.history.report_id
  )) return false;
  return true;
}

export function isAutomaticReportHistoryDeleteData(
  value: unknown
): value is AutomaticReportHistoryDeleteData {
  return hasExactKeys(value, [
    "operation", "report_id", "deleted", "cleanup_pending"
  ]) && value.operation === "research_report_history_delete" &&
    typeof value.report_id === "string" && REPORT_ID.test(value.report_id) &&
    value.deleted === true && typeof value.cleanup_pending === "boolean";
}

export function publishedAutomaticReportInner(
  value: PublishedAutomaticReportJson
): AutomaticResearchReportExport {
  return value.schema_version === "automatic_research_report_v1"
    ? value : value.report;
}
