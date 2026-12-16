import { isReleaseAssessment, type ReleaseAssessment, validateGameIdentityInput } from "./gameIdentity";

export const GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES = 512 * 1024;
export const GAME_IDENTITY_MATCH_PATH = "/api/game-identities/matches/resolve" as const;

export type GameIdentityProvider = "wikidata" | "igdb";
export type ProviderTerminalStatus =
  | "completed"
  | "empty"
  | "unavailable"
  | "failed"
  | "canceled";
export type GameLikeness = "likely_game" | "uncertain" | "likely_non_game";
export type MatchClassification =
  | "strong_match"
  | "possible_match"
  | "single_source"
  | "unresolved";
export type RuntimeReportReasonCode =
  | "current_igdb_profile_report_on_primary_route"
  | "current_wikidata_profile_report_on_primary_route"
  | "current_igdb_wikidata_profile_report_on_primary_route"
  | "identity_not_selectable"
  | "runtime_report_not_supported";
export type ReportGenerationReasonCode =
  | "identity_not_selectable"
  | "runtime_report_not_supported"
  | "explicit_generate_preflight_required";

const RUNTIME_REPORT_EXPLANATIONS: Record<RuntimeReportReasonCode, string> = {
  current_igdb_profile_report_on_primary_route:
    "The exact-ID IGDB profile report is available after explicit IGDB-only selection on the primary Research a game route.",
  current_wikidata_profile_report_on_primary_route:
    "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route.",
  current_igdb_wikidata_profile_report_on_primary_route:
    "The combined exact-ID IGDB and exact-QID Wikidata profile report is available after explicit combined selection on the primary Research a game route.",
  identity_not_selectable:
    "This identity is not selectable, so no report route is available.",
  runtime_report_not_supported:
    "No shipped report operation supports this selected source combination."
};
const REPORT_GENERATION_EXPLANATIONS: Record<ReportGenerationReasonCode, string> = {
  identity_not_selectable:
    "This identity is not selectable, so report generation is unavailable.",
  runtime_report_not_supported:
    "No shipped report operation supports this selected source combination.",
  explicit_generate_preflight_required:
    "An explicit Generate action must complete current provider, source, identity, guard, and binding preflight before report publication."
};

export interface GameIdentityMatchResolveRequest {
  game_name: string;
  language: string;
  platform?: string;
  region?: string;
  release_or_edition?: string;
}

export interface GameIdentityMatchInputValues {
  gameName: string;
  language: string;
  platform: string;
  region: string;
  releaseOrEdition: string;
}

export interface ProviderStatus {
  provider: GameIdentityProvider;
  status: ProviderTerminalStatus;
  record_count: number;
  warning_categories: string[];
  error_category: string | null;
  message: string | null;
}

export interface ProviderExternalIdentifier {
  source: string;
  uid: string;
  name: string | null;
}

export interface ProviderNamedReference {
  provider_record_id: number;
  name: string;
}

export interface ProviderRelationContext {
  version_title: string | null;
  version_parent: ProviderNamedReference | null;
  parent_game: ProviderNamedReference | null;
}

interface ProviderIdentityRecordCommon {
  record_id: string;
  source_candidate_id: string;
  display_title: string;
  aliases: string[];
  localized_titles: string[];
  entity_url: string | null;
  description: string | null;
  first_release_year: number | null;
  developers: string[];
  publishers: string[];
  platforms: string[];
  entity_class: string | null;
  entity_status: string | null;
  external_identifiers: ProviderExternalIdentifier[];
  provider_relation_context: ProviderRelationContext;
  provider_order: number;
  game_likeness: GameLikeness;
  game_likeness_reason_code: string;
}

export interface IgdbProviderIdentityRecord extends ProviderIdentityRecordCommon {
  release_assessment?: ReleaseAssessment;
  provider: "igdb";
  provider_record_id: number;
  provenance: {
    provider: "igdb";
    attribution_source: "IGDB";
    information_url: "https://www.igdb.com/";
    entity_url: string | null;
  };
}

export interface WikidataProviderIdentityRecord extends ProviderIdentityRecordCommon {
  provider: "wikidata";
  provider_record_id: string;
  provenance: {
    provider: "wikidata";
    attribution_source: "Wikidata";
    information_url: "https://www.wikidata.org/";
    entity_url: string;
    license: "CC0";
    projection_mode: "discovery_only" | "bounded_match_enrichment";
  };
}

export type ProviderIdentityRecord =
  | IgdbProviderIdentityRecord
  | WikidataProviderIdentityRecord;

export interface GameIdentityMatchCapabilities {
  identity_selectable: boolean;
  identity_selectability_reason_code: string;
  identity_selectability_explanation: string;
  runtime_report_supported: boolean;
  runtime_report_reason_code: RuntimeReportReasonCode;
  runtime_report_explanation: string;
  source_coverage_available: GameIdentityProvider[];
  report_generation_ready: false;
  report_generation_reason_code: ReportGenerationReasonCode;
  report_generation_explanation: string;
}

export interface GameIdentityMatch {
  match_id: string;
  display_title: string;
  match_classification: MatchClassification;
  presentation_group: "primary" | "secondary";
  member_record_ids: string[];
  game_likeness: GameLikeness;
  match_reason_codes: string[];
  match_explanations: string[];
  ambiguity_reason_codes: string[];
  ambiguity_notes: string[];
  hard_conflict_reason_codes: string[];
  relation_notes: string[];
  capabilities: GameIdentityMatchCapabilities;
}

export interface GameIdentityMatchRelation {
  source_match_id: string;
  target_match_id: string;
  relation_classification: "related_but_distinct" | "unresolved_relation";
  reason_codes: string[];
  explanation: string;
}

export interface GameIdentityMatchResolveData {
  operation: "game_identity_match_resolve";
  request_mode: "name";
  aggregation_revision: string;
  requested_name: string;
  requested_language: string;
  provider_statuses: [ProviderStatus, ProviderStatus];
  provider_records: ProviderIdentityRecord[];
  matches: GameIdentityMatch[];
  relations: GameIdentityMatchRelation[];
  metadata: {
    aggregation_mode: "deterministic_only";
    agent_call_count: 0;
    report_request_count: 0;
    report_generated: false;
    evidence_created: false;
    raw_provider_payload_retained: false;
    persistence: "none";
    provider_order: ["wikidata", "igdb"];
  };
}

export interface SelectedGameIdentitySourceReference {
  provider: GameIdentityProvider;
  recordId: string;
  sourceCandidateId: string;
  providerRecordId: number | string;
  selectedRecordTitle: string;
  entityUrl: string | null;
}

export interface SelectedGameIdentity {
  selectedMatchId: string;
  displayTitle: string;
  matchClassification: MatchClassification;
  sourceReferences: SelectedGameIdentitySourceReference[];
  igdbId: number | null;
  wikidataQid: string | null;
  selectionRevision: number;
  aggregationRevision: string;
  explicitUserConfirmation: true;
  capabilities: GameIdentityMatchCapabilities;
}

export type GameIdentityMatchInputErrors = Partial<Record<
  "gameName" | "language" | "platform" | "region" | "releaseOrEdition",
  string
>>;

const RECORD_KEYS = [
  "record_id", "source_candidate_id", "display_title", "aliases",
  "localized_titles", "entity_url", "description", "first_release_year",
  "developers", "publishers", "platforms", "entity_class", "entity_status",
  "external_identifiers", "provider_relation_context", "provider_order",
  "game_likeness", "game_likeness_reason_code", "provider",
  "provider_record_id", "provenance"
] as const;
const MATCH_KEYS = [
  "match_id", "display_title", "match_classification", "presentation_group",
  "member_record_ids", "game_likeness", "match_reason_codes",
  "match_explanations", "ambiguity_reason_codes", "ambiguity_notes",
  "hard_conflict_reason_codes", "relation_notes", "capabilities"
] as const;
const CAPABILITY_KEYS = [
  "identity_selectable", "identity_selectability_reason_code",
  "identity_selectability_explanation", "runtime_report_supported",
  "runtime_report_reason_code", "runtime_report_explanation",
  "source_coverage_available", "report_generation_ready",
  "report_generation_reason_code", "report_generation_explanation"
] as const;
const ERROR_CATEGORIES = new Set([
  "identity_input", "identity_configuration", "identity_busy",
  "identity_source_queue_busy", "identity_source_wait_expired",
  "identity_authentication", "identity_timeout", "identity_rate_limited",
  "identity_upstream", "identity_response_invalid", "identity_cleanup_uncertain"
]);
const ENTITY_CLASSES = new Set([
  "video game", "main/base game", "DLC", "expansion", "standalone expansion", "bundle",
  "mod", "episode", "season", "remake", "remaster", "expanded game",
  "port", "fork", "pack", "update", "version/edition", "unknown"
]);
const ENTITY_STATUSES = new Set([
  "released", "alpha", "beta", "Early Access", "offline", "cancelled",
  "rumored", "delisted", "unknown"
]);
const RECORD_ID = /^pir-[0-9a-f]{12}$/;
const MATCH_ID = /^gim-[0-9a-f]{12}$/;
const AGGREGATION_ID = /^agr-[0-9a-f]{12}$/;
const IGDB_CANDIDATE_ID = /^idc-[0-9a-f]{12}$/;
const WIKIDATA_CANDIDATE_ID = /^wdc-[0-9a-f]{12}$/;
const QID = /^Q[1-9]\d*$/;
const IGDB_URL = /^https:\/\/www\.igdb\.com\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?$/;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

function hasExactKeys(
  value: unknown,
  keys: readonly string[]
): value is Record<string, unknown> {
  return isRecord(value) && Object.keys(value).length === keys.length &&
    keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

function hasUnsafeCodeUnit(value: string): boolean {
  for (let index = 0; index < value.length; index += 1) {
    const unit = value.charCodeAt(index);
    if (unit <= 0x1f || unit === 0x7f) return true;
    if (unit >= 0xd800 && unit <= 0xdbff) {
      const next = value.charCodeAt(index + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return true;
      index += 1;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) return true;
  }
  return false;
}

function isSafeText(value: unknown, maximumScalars = 500): value is string {
  return typeof value === "string" && value.length > 0 &&
    !hasUnsafeCodeUnit(value) && Array.from(value).length <= maximumScalars &&
    new TextEncoder().encode(value).byteLength <= maximumScalars * 4 &&
    value.trim() === value;
}

function isStringArray(value: unknown, cap = 12, maximumScalars = 500): value is string[] {
  return Array.isArray(value) && value.length <= cap &&
    value.every((item) => isSafeText(item, maximumScalars)) &&
    new Set(value).size === value.length;
}

function isOptionalString(value: unknown, maximumScalars = 500): value is string | null {
  return value === null || isSafeText(value, maximumScalars);
}

function normalizeLanguage(value: string): string | null {
  const trimmed = value.normalize("NFC").trim();
  if (!/^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$/.test(trimmed)) return null;
  return trimmed.split("-").map((part, index) => {
    if (index === 0) return part.toLowerCase();
    if (/^[A-Za-z]{4}$/.test(part)) {
      return part[0]!.toUpperCase() + part.slice(1).toLowerCase();
    }
    if (/^[A-Za-z]{2}$/.test(part) || /^\d{3}$/.test(part)) {
      return part.toUpperCase();
    }
    return part.toLowerCase();
  }).join("-");
}

export function validateGameIdentityMatchInput(
  values: GameIdentityMatchInputValues
): { request: GameIdentityMatchResolveRequest | null; errors: GameIdentityMatchInputErrors } {
  const validation = validateGameIdentityInput("name", {
    ...values,
    igdbId: ""
  });
  if (!validation.request || validation.request.mode !== "name") {
    const errors: GameIdentityMatchInputErrors = {};
    if (validation.errors.gameName) errors.gameName = validation.errors.gameName;
    if (validation.errors.language) errors.language = validation.errors.language;
    if (validation.errors.platform) errors.platform = validation.errors.platform;
    if (validation.errors.region) errors.region = validation.errors.region;
    if (validation.errors.releaseOrEdition) {
      errors.releaseOrEdition = validation.errors.releaseOrEdition;
    }
    return { request: null, errors };
  }
  const request = validation.request;
  return {
    request: {
      game_name: request.game_name,
      language: request.language ?? "en",
      ...(request.platform ? { platform: request.platform } : {}),
      ...(request.region ? { region: request.region } : {}),
      ...(request.release_or_edition ? {
        release_or_edition: request.release_or_edition
      } : {})
    },
    errors: {}
  };
}

function isExternalIdentifier(value: unknown): value is ProviderExternalIdentifier {
  return hasExactKeys(value, ["source", "uid", "name"]) &&
    isSafeText(value.source, 120) && isSafeText(value.uid, 300) &&
    isOptionalString(value.name, 300);
}

function isNamedReference(value: unknown): value is ProviderNamedReference {
  return hasExactKeys(value, ["provider_record_id", "name"]) &&
    Number.isSafeInteger(value.provider_record_id) &&
    (value.provider_record_id as number) > 0 && isSafeText(value.name, 300);
}

function isRelationContext(value: unknown): value is ProviderRelationContext {
  return hasExactKeys(value, ["version_title", "version_parent", "parent_game"]) &&
    isOptionalString(value.version_title, 300) &&
    (value.version_parent === null || isNamedReference(value.version_parent)) &&
    (value.parent_game === null || isNamedReference(value.parent_game));
}

function commonRecordIsValid(value: Record<string, unknown>): boolean {
  return typeof value.record_id === "string" && RECORD_ID.test(value.record_id) &&
    isSafeText(value.display_title, 300) && isStringArray(value.aliases, 12, 300) &&
    isStringArray(value.localized_titles, 12, 300) &&
    isOptionalString(value.entity_url, 500) && isOptionalString(value.description) &&
    (value.first_release_year === null ||
      (Number.isInteger(value.first_release_year) &&
       (value.first_release_year as number) >= 1970 &&
       (value.first_release_year as number) <= 9999)) &&
    isStringArray(value.developers, 12, 300) &&
    isStringArray(value.publishers, 12, 300) &&
    isStringArray(value.platforms, 12, 300) &&
    (value.entity_class === null || ENTITY_CLASSES.has(String(value.entity_class))) &&
    (value.entity_status === null || ENTITY_STATUSES.has(String(value.entity_status))) &&
    Array.isArray(value.external_identifiers) &&
    value.external_identifiers.length <= (value.provider === "wikidata" ? 24 : 12) &&
    value.external_identifiers.every(isExternalIdentifier) &&
    isRelationContext(value.provider_relation_context) &&
    Number.isInteger(value.provider_order) && (value.provider_order as number) >= 0 &&
    (value.provider_order as number) <= 4 &&
    ["likely_game", "uncertain", "likely_non_game"].includes(String(value.game_likeness)) &&
    isSafeText(value.game_likeness_reason_code, 80);
}

function isProviderRecord(value: unknown): value is ProviderIdentityRecord {
  if (!hasExactKeys(value, RECORD_KEYS) &&
      !(hasExactKeys(value, [...RECORD_KEYS, "release_assessment"]) && value.provider === "igdb" &&
        isReleaseAssessment(value.release_assessment))) return false;
  if (!commonRecordIsValid(value)) return false;
  const record = value as unknown as ProviderIdentityRecord;
  if (record.provider === "igdb") {
    if (!IGDB_CANDIDATE_ID.test(record.source_candidate_id) ||
        !Number.isSafeInteger(record.provider_record_id) ||
        record.provider_record_id <= 0 || record.description !== null ||
        record.game_likeness !== "likely_game" ||
        record.entity_class === "video game" ||
        !(record.entity_url === null || IGDB_URL.test(record.entity_url)) ||
        !hasExactKeys(record.provenance, [
          "provider", "attribution_source", "information_url", "entity_url"
        ])) return false;
    const provenance = record.provenance;
    return provenance.provider === "igdb" && provenance.attribution_source === "IGDB" &&
      provenance.information_url === "https://www.igdb.com/" &&
      provenance.entity_url === record.entity_url;
  }
  if (record.provider !== "wikidata" ||
      !WIKIDATA_CANDIDATE_ID.test(record.source_candidate_id) ||
      !QID.test(record.provider_record_id) ||
      !hasExactKeys(record.provenance, [
        "provider", "attribution_source", "information_url", "entity_url", "license",
        "projection_mode"
      ])) return false;
  const expectedUrl = `https://www.wikidata.org/wiki/${record.provider_record_id}`;
  const provenance = record.provenance;
  const discoveryFieldsAreValid = provenance.projection_mode === "discovery_only"
    ? record.aliases.length === 0 && record.first_release_year === null &&
      record.entity_class === null && record.external_identifiers.length === 0
    : provenance.projection_mode === "bounded_match_enrichment" &&
      (record.entity_class === null || record.entity_class === "video game") &&
      record.external_identifiers.every(identifier => ["igdb", "steam"].includes(identifier.source.toLowerCase())) &&
      ["igdb", "steam"].every(source =>
        record.external_identifiers.filter(identifier => identifier.source.toLowerCase() === source).length <= 12);
  return record.entity_url === expectedUrl && discoveryFieldsAreValid &&
    record.localized_titles.length === 0 &&
    record.developers.length === 0 && record.publishers.length === 0 &&
    record.platforms.length === 0 && record.entity_status === null &&
    record.provider_relation_context.version_title === null &&
    record.provider_relation_context.version_parent === null &&
    record.provider_relation_context.parent_game === null &&
    provenance.provider === "wikidata" &&
    provenance.attribution_source === "Wikidata" &&
    provenance.information_url === "https://www.wikidata.org/" &&
    provenance.entity_url === expectedUrl && provenance.license === "CC0";
}

function isProviderStatus(value: unknown, provider: GameIdentityProvider): value is ProviderStatus {
  if (!hasExactKeys(value, [
    "provider", "status", "record_count", "warning_categories",
    "error_category", "message"
  ]) || value.provider !== provider ||
      !["completed", "empty", "unavailable", "failed", "canceled"].includes(String(value.status)) ||
      !Number.isInteger(value.record_count) || (value.record_count as number) < 0 ||
      (value.record_count as number) > 5 || !isStringArray(value.warning_categories, 12, 80) ||
      !(value.error_category === null ||
        (typeof value.error_category === "string" && ERROR_CATEGORIES.has(value.error_category))) ||
      !isOptionalString(value.message, 300)) return false;
  const count = value.record_count as number;
  if (value.status === "completed") return count > 0 && value.error_category === null;
  if (value.status === "empty") return count === 0 && value.error_category === null;
  return count === 0 && value.error_category !== null;
}

function isCapabilities(value: unknown): value is GameIdentityMatchCapabilities {
  if (!hasExactKeys(value, CAPABILITY_KEYS)) return false;
  if (typeof value.identity_selectable !== "boolean" ||
      !isSafeText(value.identity_selectability_reason_code, 80) ||
      !isSafeText(value.identity_selectability_explanation, 400) ||
      typeof value.runtime_report_supported !== "boolean" ||
      typeof value.runtime_report_reason_code !== "string" ||
      !(value.runtime_report_reason_code in RUNTIME_REPORT_EXPLANATIONS) ||
      value.runtime_report_explanation !== RUNTIME_REPORT_EXPLANATIONS[
        value.runtime_report_reason_code as RuntimeReportReasonCode
      ] ||
      !isSafeText(value.runtime_report_explanation, 400) ||
      value.report_generation_ready !== false ||
      typeof value.report_generation_reason_code !== "string" ||
      !(value.report_generation_reason_code in REPORT_GENERATION_EXPLANATIONS) ||
      value.report_generation_explanation !== REPORT_GENERATION_EXPLANATIONS[
        value.report_generation_reason_code as ReportGenerationReasonCode
      ] || !isSafeText(value.report_generation_explanation, 400) ||
      !Array.isArray(value.source_coverage_available) ||
      value.source_coverage_available.length < 1 ||
      value.source_coverage_available.length > 2 ||
      !value.source_coverage_available.every((provider) =>
        provider === "wikidata" || provider === "igdb") ||
      new Set(value.source_coverage_available).size !==
        value.source_coverage_available.length ||
      value.source_coverage_available.join(",") !==
        ["wikidata", "igdb"].filter((provider) =>
          (value.source_coverage_available as GameIdentityProvider[]).includes(
            provider as GameIdentityProvider
          )).join(",")) return false;
  const providers = value.source_coverage_available as GameIdentityProvider[];
  const supported = value.identity_selectable &&
    (providers.join(",") === "igdb" || providers.join(",") === "wikidata" ||
     providers.join(",") === "wikidata,igdb");
  if (value.runtime_report_supported !== supported) return false;
  const runtimeCode: RuntimeReportReasonCode = !value.identity_selectable
    ? "identity_not_selectable"
    : !supported
      ? "runtime_report_not_supported"
      : providers.join(",") === "igdb"
        ? "current_igdb_profile_report_on_primary_route"
        : providers.join(",") === "wikidata"
          ? "current_wikidata_profile_report_on_primary_route"
          : "current_igdb_wikidata_profile_report_on_primary_route";
  const generationCode: ReportGenerationReasonCode = !value.identity_selectable
    ? "identity_not_selectable"
    : supported
      ? "explicit_generate_preflight_required"
      : "runtime_report_not_supported";
  return value.runtime_report_reason_code === runtimeCode &&
    value.report_generation_reason_code === generationCode;
}

function isMatch(value: unknown): value is GameIdentityMatch {
  if (!hasExactKeys(value, MATCH_KEYS) || typeof value.match_id !== "string" ||
      !MATCH_ID.test(value.match_id) || !isSafeText(value.display_title, 300) ||
      !["strong_match", "possible_match", "single_source", "unresolved"].includes(String(value.match_classification)) ||
      !["primary", "secondary"].includes(String(value.presentation_group)) ||
      !Array.isArray(value.member_record_ids) || value.member_record_ids.length < 1 ||
      value.member_record_ids.length > 2 || !value.member_record_ids.every((id) =>
        typeof id === "string" && RECORD_ID.test(id)) ||
      new Set(value.member_record_ids).size !== value.member_record_ids.length ||
      !["likely_game", "uncertain", "likely_non_game"].includes(String(value.game_likeness)) ||
      !isStringArray(value.match_reason_codes, 12, 80) ||
      !isStringArray(value.match_explanations, 12, 400) ||
      !isStringArray(value.ambiguity_reason_codes, 12, 80) ||
      !isStringArray(value.ambiguity_notes, 12, 400) ||
      !isStringArray(value.hard_conflict_reason_codes, 12, 80) ||
      !isStringArray(value.relation_notes, 12, 400) || !isCapabilities(value.capabilities)) {
    return false;
  }
  const crossProvider = value.match_classification === "strong_match" ||
    value.match_classification === "possible_match";
  if ((crossProvider && value.member_record_ids.length !== 2) ||
      (!crossProvider && value.member_record_ids.length !== 1)) return false;
  const expectedSelectable = value.match_classification !== "unresolved" &&
    value.game_likeness === "likely_game";
  if (value.capabilities.identity_selectable !== expectedSelectable) {
    return false;
  }
  return value.presentation_group ===
    (value.capabilities.identity_selectable ? "primary" : "secondary") &&
    !(value.game_likeness === "likely_non_game" && value.capabilities.identity_selectable);
}

function isRelation(value: unknown): value is GameIdentityMatchRelation {
  return hasExactKeys(value, [
    "source_match_id", "target_match_id", "relation_classification",
    "reason_codes", "explanation"
  ]) && typeof value.source_match_id === "string" && MATCH_ID.test(value.source_match_id) &&
    typeof value.target_match_id === "string" && MATCH_ID.test(value.target_match_id) &&
    value.source_match_id !== value.target_match_id &&
    ["related_but_distinct", "unresolved_relation"].includes(String(value.relation_classification)) &&
    isStringArray(value.reason_codes, 12, 80) && value.reason_codes.length > 0 &&
    isSafeText(value.explanation, 400);
}

function isMetadata(value: unknown): boolean {
  return hasExactKeys(value, [
    "aggregation_mode", "agent_call_count", "report_request_count",
    "report_generated", "evidence_created", "raw_provider_payload_retained",
    "persistence", "provider_order"
  ]) && value.aggregation_mode === "deterministic_only" &&
    value.agent_call_count === 0 && value.report_request_count === 0 &&
    value.report_generated === false && value.evidence_created === false &&
    value.raw_provider_payload_retained === false && value.persistence === "none" &&
    Array.isArray(value.provider_order) && value.provider_order.length === 2 &&
    value.provider_order[0] === "wikidata" && value.provider_order[1] === "igdb";
}

export function isGameIdentityMatchResolveData(
  value: unknown,
  request?: GameIdentityMatchResolveRequest
): value is GameIdentityMatchResolveData {
  if (!hasExactKeys(value, [
    "operation", "request_mode", "aggregation_revision", "requested_name",
    "requested_language", "provider_statuses", "provider_records", "matches",
    "relations", "metadata"
  ]) || value.operation !== "game_identity_match_resolve" || value.request_mode !== "name" ||
      typeof value.aggregation_revision !== "string" ||
      !AGGREGATION_ID.test(value.aggregation_revision) ||
      !isSafeText(value.requested_name, 120) ||
      typeof value.requested_language !== "string" ||
      normalizeLanguage(value.requested_language) !== value.requested_language ||
      !Array.isArray(value.provider_statuses) || value.provider_statuses.length !== 2 ||
      !isProviderStatus(value.provider_statuses[0], "wikidata") ||
      !isProviderStatus(value.provider_statuses[1], "igdb") ||
      !Array.isArray(value.provider_records) || value.provider_records.length > 10 ||
      !value.provider_records.every(isProviderRecord) || !Array.isArray(value.matches) ||
      value.matches.length > 10 || !value.matches.every(isMatch) ||
      !Array.isArray(value.relations) || value.relations.length > 20 ||
      !value.relations.every(isRelation) || !isMetadata(value.metadata)) return false;
  if (new TextEncoder().encode(JSON.stringify(value)).byteLength >
      GAME_IDENTITY_MATCH_MAX_RESPONSE_BYTES) return false;
  if (request) {
    if (value.requested_name !== request.game_name ||
        value.requested_language !== request.language) return false;
  }
  const providerRecords = value.provider_records;
  const recordIds = providerRecords.map((record) => record.record_id);
  const nativeIds = providerRecords.map((record) =>
    `${record.provider}:${String(record.provider_record_id)}`);
  if (new Set(recordIds).size !== recordIds.length ||
      new Set(nativeIds).size !== nativeIds.length) return false;
  const expectedRecordOrder = [...providerRecords].sort((left, right) =>
    (["wikidata", "igdb"].indexOf(left.provider) -
     ["wikidata", "igdb"].indexOf(right.provider)) ||
    left.provider_order - right.provider_order || left.record_id.localeCompare(right.record_id));
  if (expectedRecordOrder.some((record, index) => record.record_id !==
      providerRecords[index]?.record_id)) return false;
  for (const [index, provider] of (["wikidata", "igdb"] as const).entries()) {
    const count = providerRecords.filter((record) => record.provider === provider).length;
    if (value.provider_statuses[index]!.record_count !== count) return false;
  }
  const matchIds = value.matches.map((match) => match.match_id);
  if (new Set(matchIds).size !== matchIds.length) return false;
  const references = value.matches.flatMap((match) => match.member_record_ids);
  if (references.length !== recordIds.length || new Set(references).size !== references.length ||
      references.some((recordId) => !recordIds.includes(recordId))) return false;
  const recordById = new Map(providerRecords.map((record) => [record.record_id, record]));
  for (const match of value.matches) {
    const members = match.member_record_ids.map((recordId) => recordById.get(recordId)!);
    if (members.length === 2 && members[0]!.provider === members[1]!.provider) return false;
    const providers = (["wikidata", "igdb"] as const).filter((provider) =>
      members.some((member) => member.provider === provider));
    if (providers.join(",") !== match.capabilities.source_coverage_available.join(",")) {
      return false;
    }
    if (match.match_classification === "single_source" && members[0]!.provider === "wikidata" &&
        members[0]!.game_likeness === "uncertain" && match.capabilities.identity_selectable) {
      return false;
    }
  }
  const relationKeys = new Set<string>();
  for (const relation of value.relations) {
    if (!matchIds.includes(relation.source_match_id) ||
        !matchIds.includes(relation.target_match_id)) return false;
    const key = `${relation.source_match_id}:${relation.target_match_id}:${relation.relation_classification}`;
    if (relationKeys.has(key)) return false;
    relationKeys.add(key);
  }
  return true;
}

export function buildSelectedGameIdentity(
  data: GameIdentityMatchResolveData,
  match: GameIdentityMatch,
  selectionRevision: number
): SelectedGameIdentity {
  if (!match.capabilities.identity_selectable || !Number.isSafeInteger(selectionRevision) ||
      selectionRevision < 1 || !data.matches.some((item) => item.match_id === match.match_id)) {
    throw new Error("Only a published selectable match can create a selected identity.");
  }
  const recordById = new Map(data.provider_records.map((record) => [record.record_id, record]));
  const records = match.member_record_ids.map((recordId) => {
    const record = recordById.get(recordId);
    if (!record) throw new Error("Selected match member is missing.");
    return record;
  });
  const igdb = records.find((record) => record.provider === "igdb");
  const wikidata = records.find((record) => record.provider === "wikidata");
  return {
    selectedMatchId: match.match_id,
    displayTitle: match.display_title,
    matchClassification: match.match_classification,
    sourceReferences: records.map((record) => ({
      provider: record.provider,
      recordId: record.record_id,
      sourceCandidateId: record.source_candidate_id,
      providerRecordId: record.provider_record_id,
      selectedRecordTitle: record.display_title,
      entityUrl: record.entity_url
    })),
    igdbId: igdb?.provider === "igdb" ? igdb.provider_record_id : null,
    wikidataQid: wikidata?.provider === "wikidata" ?
      wikidata.provider_record_id : null,
    selectionRevision,
    aggregationRevision: data.aggregation_revision,
    explicitUserConfirmation: true,
    capabilities: match.capabilities
  };
}
