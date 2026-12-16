export const IDENTITY_INFORMATION_URL = "https://www.igdb.com/" as const;
const IDENTITY_ENTITY_URL_PATTERN =
  /^https:\/\/www\.igdb\.com\/games\/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?$/;
export const IDENTITY_MAX_FINAL_CANDIDATES = 5;
export const IDENTITY_MAX_LIST_ITEMS = 12;
export const IDENTITY_MAX_NAME_SCALARS = 120;
export const IDENTITY_MAX_NAME_BYTES = 480;
export const IDENTITY_MAX_PLATFORM_SCALARS = 64;
export const IDENTITY_MAX_PLATFORM_BYTES = 256;
export const IDENTITY_MAX_REGION_SCALARS = 32;
export const IDENTITY_MAX_REGION_BYTES = 128;
export const IDENTITY_MAX_LANGUAGE_BYTES = 35;
export const IDENTITY_MAX_RESPONSE_BYTES = 192 * 1024;
export const RESEARCH_OBJECTIVE_MAX_CODE_UNITS = 500;

export type GameIdentityEntityClass =
  | "main/base game"
  | "DLC"
  | "expansion"
  | "standalone expansion"
  | "bundle"
  | "mod"
  | "episode"
  | "season"
  | "remake"
  | "remaster"
  | "expanded game"
  | "port"
  | "fork"
  | "pack"
  | "update"
  | "version/edition"
  | "unknown";

export type GameIdentityEntityStatus =
  | "released"
  | "alpha"
  | "beta"
  | "Early Access"
  | "offline"
  | "cancelled"
  | "rumored"
  | "delisted"
  | "unknown";

export interface NameGameIdentityRequest {
  mode: "name";
  game_name: string;
  platform?: string;
  region?: string;
  language?: string;
  release_or_edition?: string;
}

export interface ExactGameIdentityRequest {
  mode: "igdb_id";
  igdb_id: number;
}

export type GameIdentityResolveRequest =
  | NameGameIdentityRequest
  | ExactGameIdentityRequest;

export type GameIdentityConfirmationKind =
  | "analyst_supplied"
  | "igdb_candidate"
  | "wikidata_candidate";

export interface ConfirmedGameIdentity {
  title: string;
  confirmationKind: GameIdentityConfirmationKind;
  revision: number;
}

export interface LegacyConfirmedGameSetup extends ConfirmedGameIdentity {
  businessQuestion: string;
}

export interface AnalystGameSetupValidationResult {
  title: string | null;
  businessQuestion: string;
  errors: Partial<Record<"analystTitle" | "researchObjective", string>>;
}

export interface GameIdentityNamedReference {
  source_game_id: number;
  name: string;
}

export interface GameIdentityVersionContext {
  version_title: string | null;
  version_parent: GameIdentityNamedReference | null;
  parent_game: GameIdentityNamedReference | null;
}

export interface GameIdentityRelease {
  date: number | null;
  human: string | null;
  platform: string | null;
  region: string | null;
  status: string | null;
}

export interface GameIdentityReleaseContext {
  first_release_date: number | null;
  releases: GameIdentityRelease[];
  assessment?: ReleaseAssessment;
}

export interface ReleaseAssessment {
  version: "windows-release-v1";
  verdict: "supported" | "insufficient" | "conflict" | "different-edition";
  source: "igdb" | "official" | "none";
  overall: string | null;
  kind: string | null;
  checked: number;
  retained: number;
  coverage: "missing" | "complete" | "limited";
  windows_full: number;
  conflicts: number;
}

export interface GameIdentityExternalId {
  source: string;
  uid: string;
  name: string | null;
}

export interface GameIdentityProvenance {
  provider: "igdb";
  source_game_id: number;
  information_url: typeof IDENTITY_INFORMATION_URL;
  entity_url: string | null;
}

export interface GameIdentityCandidate {
  candidate_id: string;
  source: "igdb";
  source_game_id: number;
  canonical_title: string;
  alternative_titles: string[];
  localized_titles: string[];
  entity_class: GameIdentityEntityClass;
  entity_status: GameIdentityEntityStatus;
  version_or_parent_context: GameIdentityVersionContext;
  developer_names: string[];
  publisher_names: string[];
  platforms: string[];
  release_context: GameIdentityReleaseContext;
  external_ids: GameIdentityExternalId[];
  identity_provenance: GameIdentityProvenance;
  match_reasons: string[];
  ambiguity_notes: string[];
  requires_confirmation: true;
}

export interface GameIdentityResolveData {
  operation: "game_identity_resolve";
  provider: "igdb";
  request_mode: "name" | "igdb_id";
  candidates: GameIdentityCandidate[];
  attribution: {
    source: "IGDB";
    information_url: typeof IDENTITY_INFORMATION_URL;
  };
}

export interface GameIdentityValidationResult {
  request: GameIdentityResolveRequest | null;
  errors: Record<string, string>;
}

const ENTITY_CLASSES = new Set<GameIdentityEntityClass>([
  "main/base game", "DLC", "expansion", "standalone expansion", "bundle",
  "mod", "episode", "season", "remake", "remaster", "expanded game",
  "port", "fork", "pack", "update", "version/edition", "unknown"
]);
const ENTITY_STATUSES = new Set<GameIdentityEntityStatus>([
  "released", "alpha", "beta", "Early Access", "offline", "cancelled",
  "rumored", "delisted", "unknown"
]);
const CANDIDATE_KEYS = [
  "candidate_id", "source", "source_game_id", "canonical_title",
  "alternative_titles", "localized_titles", "entity_class", "entity_status",
  "version_or_parent_context", "developer_names", "publisher_names", "platforms",
  "release_context", "external_ids", "identity_provenance", "match_reasons",
  "ambiguity_notes", "requires_confirmation"
] as const;

const PROVIDER_MAIN_UNVERIFIED_NOTE =
  "IGDB labels this record as Main Game, but product-semantic base-game status is not independently established.";
const PROVIDER_GAME_UNVERIFIED_NOTE =
  "IGDB labels this record as Game, but product-semantic base-game status is not independently established.";
const PROVIDER_METADATA_CONFLICT_NOTE =
  "IGDB labels this record as Main Game, but provider-supplied version or parent metadata conflicts with publishing it as a base game.";
const PROVIDER_MAIN_PRIORITY_NOTES = new Set<string>([
  PROVIDER_MAIN_UNVERIFIED_NOTE,
  PROVIDER_GAME_UNVERIFIED_NOTE,
  PROVIDER_METADATA_CONFLICT_NOTE
]);

const PROVIDER_TITLE_SCALARS = 300;
const PROVIDER_TITLE_BYTES = 1200;
const PROVIDER_LABEL_SCALARS = 200;
const PROVIDER_LABEL_BYTES = 800;
const PROVIDER_SHORT_SCALARS = 128;
const PROVIDER_SHORT_BYTES = 512;
const PROVIDER_EXTERNAL_SCALARS = 256;
const PROVIDER_EXTERNAL_BYTES = 1024;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const hasExactKeys = (value: unknown, keys: readonly string[]): value is Record<string, unknown> =>
  isRecord(value) && Object.keys(value).length === keys.length &&
  keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
const isPositiveInteger = (value: unknown): value is number =>
  Number.isSafeInteger(value) && Number(value) > 0;
const isNullablePositiveInteger = (value: unknown): value is number | null =>
  value === null || isPositiveInteger(value);
const isSafeBoundedText = (
  value: unknown,
  maximumScalars: number,
  maximumBytes: number
): value is string => typeof value === "string" && value.length > 0 &&
  value === value.normalize("NFC").trim() && !hasUnsafeCodeUnit(value) &&
  Array.from(value).length <= maximumScalars &&
  new TextEncoder().encode(value).byteLength <= maximumBytes;
const isNullableBoundedText = (
  value: unknown,
  maximumScalars: number,
  maximumBytes: number
): value is string | null => value === null ||
  isSafeBoundedText(value, maximumScalars, maximumBytes);
const isBoundedStringArray = (
  value: unknown,
  maximumScalars: number,
  maximumBytes: number
): value is string[] => Array.isArray(value) &&
  value.length <= IDENTITY_MAX_LIST_ITEMS &&
  value.every((item) => isSafeBoundedText(item, maximumScalars, maximumBytes));

function isNamedReference(value: unknown): value is GameIdentityNamedReference {
  return hasExactKeys(value, ["source_game_id", "name"]) &&
    isPositiveInteger(value.source_game_id) &&
    isSafeBoundedText(value.name, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES);
}

function isVersionContext(value: unknown): value is GameIdentityVersionContext {
  return hasExactKeys(value, ["version_title", "version_parent", "parent_game"]) &&
    isNullableBoundedText(
      value.version_title, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) &&
    (value.version_parent === null || isNamedReference(value.version_parent)) &&
    (value.parent_game === null || isNamedReference(value.parent_game));
}

function isRelease(value: unknown): value is GameIdentityRelease {
  return hasExactKeys(value, ["date", "human", "platform", "region", "status"]) &&
    isNullablePositiveInteger(value.date) &&
    isNullableBoundedText(value.human, PROVIDER_SHORT_SCALARS, PROVIDER_SHORT_BYTES) &&
    isNullableBoundedText(value.platform, PROVIDER_SHORT_SCALARS, PROVIDER_SHORT_BYTES) &&
    isNullableBoundedText(value.region, PROVIDER_SHORT_SCALARS, PROVIDER_SHORT_BYTES) &&
    isNullableBoundedText(value.status, PROVIDER_SHORT_SCALARS, PROVIDER_SHORT_BYTES);
}

function releaseCount(value: unknown, limit: number): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 && value <= limit;
}

function releaseLabel(value: unknown): boolean {
  // Padded raw labels can arrive with a negative verdict. Do not normalize them into a match.
  return value === null || (typeof value === "string" && value.length > 0 &&
    Array.from(value).length <= 180 && !hasUnsafeCodeUnit(value) &&
    !/[\u0080-\u009f\u202a-\u202e\u2066-\u2069]/u.test(value));
}

/** Validate the server's finding. Never infer release or selection eligibility from dates here. */
export function isReleaseAssessment(value: unknown): value is ReleaseAssessment {
  if (!hasExactKeys(value, ["version", "verdict", "source", "overall", "kind",
    "checked", "retained", "coverage", "windows_full", "conflicts"]) ||
    value.version !== "windows-release-v1" ||
    typeof value.verdict !== "string" ||
    !["supported", "insufficient", "conflict", "different-edition"].includes(value.verdict) ||
    (value.source !== "igdb" && value.source !== "official" && value.source !== "none") ||
    !releaseLabel(value.overall) || !releaseLabel(value.kind) ||
    !releaseCount(value.checked, 32) || !releaseCount(value.retained, value.checked) ||
    !releaseCount(value.windows_full, value.checked) || !releaseCount(value.conflicts, value.checked)) return false;

  const coverage = value.checked === 0 ? "missing" : value.retained === value.checked ? "complete" : "limited";
  if (value.coverage !== coverage || value.windows_full + value.conflicts > value.checked) return false;
  if (value.verdict !== "supported") return value.source === "none" &&
    (value.verdict !== "insufficient" || value.conflicts === 0);
  return value.kind === "Main Game" && (value.overall === null || value.overall === "Released") &&
    value.conflicts === 0 && (value.windows_full > 0 ? value.source === "igdb" : value.source === "official");
}

function isReleaseContext(value: unknown): value is GameIdentityReleaseContext {
  const fields = ["first_release_date", "releases"];
  if (!hasExactKeys(value, fields) && !hasExactKeys(value, [...fields, "assessment"])) return false;
  return isNullablePositiveInteger(value.first_release_date) && Array.isArray(value.releases) &&
    ("assessment" in value
      ? isReleaseAssessment(value.assessment) && value.assessment.retained === value.releases.length
      : value.releases.length <= IDENTITY_MAX_LIST_ITEMS) && value.releases.every(isRelease);
}

function isExternalId(value: unknown): value is GameIdentityExternalId {
  return hasExactKeys(value, ["source", "uid", "name"]) &&
    isSafeBoundedText(value.source, PROVIDER_SHORT_SCALARS, PROVIDER_SHORT_BYTES) &&
    isSafeBoundedText(value.uid, PROVIDER_EXTERNAL_SCALARS, PROVIDER_EXTERNAL_BYTES) &&
    isNullableBoundedText(value.name, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES);
}

function isProvenance(value: unknown): value is GameIdentityProvenance {
  return hasExactKeys(value, [
    "provider", "source_game_id", "information_url", "entity_url"
  ]) &&
    value.provider === "igdb" && isPositiveInteger(value.source_game_id) &&
    value.information_url === IDENTITY_INFORMATION_URL &&
    (value.entity_url === null || (
      typeof value.entity_url === "string" && IDENTITY_ENTITY_URL_PATTERN.test(value.entity_url)
    ));
}

function isCandidate(value: unknown): value is GameIdentityCandidate {
  return hasExactKeys(value, CANDIDATE_KEYS) &&
    typeof value.candidate_id === "string" && /^idc-[0-9a-f]{12}$/.test(value.candidate_id) &&
    value.source === "igdb" && isPositiveInteger(value.source_game_id) &&
    isSafeBoundedText(
      value.canonical_title, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) &&
    isBoundedStringArray(
      value.alternative_titles, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) &&
    isBoundedStringArray(
      value.localized_titles, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) &&
    ENTITY_CLASSES.has(value.entity_class as GameIdentityEntityClass) &&
    ENTITY_STATUSES.has(value.entity_status as GameIdentityEntityStatus) &&
    isVersionContext(value.version_or_parent_context) &&
    isBoundedStringArray(
      value.developer_names, PROVIDER_LABEL_SCALARS, PROVIDER_LABEL_BYTES
    ) &&
    isBoundedStringArray(
      value.publisher_names, PROVIDER_LABEL_SCALARS, PROVIDER_LABEL_BYTES
    ) &&
    isBoundedStringArray(
      value.platforms, PROVIDER_LABEL_SCALARS, PROVIDER_LABEL_BYTES
    ) && isReleaseContext(value.release_context) &&
    Array.isArray(value.external_ids) && value.external_ids.length <= IDENTITY_MAX_LIST_ITEMS &&
    value.external_ids.every(isExternalId) && isProvenance(value.identity_provenance) &&
    value.identity_provenance.source_game_id === value.source_game_id &&
    isBoundedStringArray(
      value.match_reasons, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) &&
    isBoundedStringArray(
      value.ambiguity_notes, PROVIDER_TITLE_SCALARS, PROVIDER_TITLE_BYTES
    ) && value.requires_confirmation === true;
}

export function isGameIdentityResolveData(
  value: unknown,
  request?: GameIdentityResolveRequest
): value is GameIdentityResolveData {
  if (!hasExactKeys(value, [
    "operation", "provider", "request_mode", "candidates", "attribution"
  ]) || value.operation !== "game_identity_resolve" || value.provider !== "igdb" ||
      (value.request_mode !== "name" && value.request_mode !== "igdb_id") ||
      (request !== undefined && value.request_mode !== request.mode) ||
      !Array.isArray(value.candidates) ||
      value.candidates.length > IDENTITY_MAX_FINAL_CANDIDATES ||
      !value.candidates.every(isCandidate) ||
      !hasExactKeys(value.attribution, ["source", "information_url"]) ||
      value.attribution.source !== "IGDB" ||
      value.attribution.information_url !== IDENTITY_INFORMATION_URL) return false;
  if (new TextEncoder().encode(JSON.stringify(value)).byteLength >
      IDENTITY_MAX_RESPONSE_BYTES) return false;
  const ids = value.candidates.map((candidate) => candidate.source_game_id);
  const candidateIds = value.candidates.map((candidate) => candidate.candidate_id);
  if (new Set(ids).size !== ids.length ||
      new Set(candidateIds).size !== candidateIds.length) return false;
  if (request === undefined) return true;
  if (value.candidates.some((candidate) => candidate.candidate_id !==
      gameIdentityCandidateId(request, candidate.source_game_id))) return false;
  return request.mode === "name" || (value.candidates.length <= 1 &&
    (value.candidates.length === 0 || value.candidates[0]!.source_game_id === request.igdb_id));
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

function normalizeBoundedText(
  value: string,
  minimumScalars: number,
  maximumScalars: number,
  maximumBytes: number
): string | null {
  if (hasUnsafeCodeUnit(value)) return null;
  const normalized = value.normalize("NFC").trim();
  if (hasUnsafeCodeUnit(normalized)) return null;
  const scalarLength = Array.from(normalized).length;
  if (scalarLength < minimumScalars || scalarLength > maximumScalars) return null;
  if (new TextEncoder().encode(normalized).byteLength > maximumBytes) return null;
  return normalized;
}

export function validateResearchObjective(value: string): {
  businessQuestion: string;
  error: string | null;
} {
  if (value.length > RESEARCH_OBJECTIVE_MAX_CODE_UNITS) {
    return {
      businessQuestion: "",
      error: `Use ${RESEARCH_OBJECTIVE_MAX_CODE_UNITS} characters or fewer.`
    };
  }
  return { businessQuestion: value.trim(), error: null };
}

export function validateAnalystGameSetup(
  analystTitle: string,
  researchObjective: string
): AnalystGameSetupValidationResult {
  const title = normalizeBoundedText(
    analystTitle, 1, IDENTITY_MAX_NAME_SCALARS, IDENTITY_MAX_NAME_BYTES
  );
  const objective = validateResearchObjective(researchObjective);
  const errors: AnalystGameSetupValidationResult["errors"] = {};
  if (!title) {
    errors.analystTitle =
      "Enter 1–120 safe Unicode characters (480 UTF-8 bytes maximum).";
  }
  if (objective.error) errors.researchObjective = objective.error;
  return { title, businessQuestion: objective.businessQuestion, errors };
}

function normalizeLanguage(value: string): string | null {
  const normalized = normalizeBoundedText(value, 2, 35, IDENTITY_MAX_LANGUAGE_BYTES);
  if (!normalized || !/^[\x00-\x7f]+$/.test(normalized) || /\s/.test(normalized)) return null;
  const parts = normalized.split("-");
  if (!/^[A-Za-z]{2,8}$/.test(parts[0] ?? "") || parts.some((part) =>
    !/^[A-Za-z0-9]{1,8}$/.test(part))) return null;
  return parts.map((part, index) => {
    if (index === 0) return part.toLowerCase();
    if (/^[A-Za-z]{4}$/.test(part)) return part[0]!.toUpperCase() + part.slice(1).toLowerCase();
    if (/^[A-Za-z]{2}$/.test(part) || /^\d{3}$/.test(part)) return part.toUpperCase();
    return part.toLowerCase();
  }).join("-");
}

export function validateGameIdentityInput(
  mode: "name" | "igdb_id",
  values: {
    gameName: string;
    igdbId: string;
    platform: string;
    region: string;
    language: string;
    releaseOrEdition: string;
  }
): GameIdentityValidationResult {
  const errors: Record<string, string> = {};
  if (mode === "igdb_id") {
    if (!/^[1-9]\d*$/.test(values.igdbId.trim())) {
      errors.igdbId = "Enter a positive IGDB integer without spaces or signs.";
      return { request: null, errors };
    }
    const id = Number(values.igdbId.trim());
    if (!Number.isSafeInteger(id)) {
      errors.igdbId = "The IGDB ID is too large for a safe browser integer.";
      return { request: null, errors };
    }
    return { request: { mode: "igdb_id", igdb_id: id }, errors };
  }
  const gameName = normalizeBoundedText(
    values.gameName, 1, IDENTITY_MAX_NAME_SCALARS, IDENTITY_MAX_NAME_BYTES
  );
  if (!gameName) errors.gameName = "Enter 1–120 safe Unicode characters (480 UTF-8 bytes maximum).";
  const optional = {
    platform: values.platform ? normalizeBoundedText(
      values.platform, 1, IDENTITY_MAX_PLATFORM_SCALARS, IDENTITY_MAX_PLATFORM_BYTES
    ) : undefined,
    region: values.region ? normalizeBoundedText(
      values.region, 2, IDENTITY_MAX_REGION_SCALARS, IDENTITY_MAX_REGION_BYTES
    ) : undefined,
    language: values.language ? normalizeLanguage(values.language) : undefined,
    release_or_edition: values.releaseOrEdition ? normalizeBoundedText(
      values.releaseOrEdition, 1, IDENTITY_MAX_NAME_SCALARS, IDENTITY_MAX_NAME_BYTES
    ) : undefined
  };
  if (values.platform && !optional.platform) errors.platform = "Enter 1–64 safe Unicode characters.";
  if (values.region && !optional.region) errors.region = "Enter 2–32 safe Unicode characters.";
  if (values.language && !optional.language) errors.language = "Enter a valid 2–35 character language tag.";
  if (values.releaseOrEdition && !optional.release_or_edition) {
    errors.releaseOrEdition = "Enter 1–120 safe Unicode characters.";
  }
  if (!gameName || Object.keys(errors).length > 0) return { request: null, errors };
  return {
    request: {
      mode: "name",
      game_name: gameName,
      ...(optional.platform ? { platform: optional.platform } : {}),
      ...(optional.region ? { region: optional.region } : {}),
      ...(optional.language ? { language: optional.language } : {}),
      ...(optional.release_or_edition ? {
        release_or_edition: optional.release_or_edition
      } : {})
    },
    errors
  };
}

const matchText = (value: string) => value.normalize("NFC").toLowerCase();
const containsHint = (hint: string | undefined, values: string[]) => {
  if (!hint) return false;
  const needle = matchText(hint);
  return values.some((value) => {
    const normalized = matchText(value);
    return normalized.length > 0 &&
      (needle.includes(normalized) || normalized.includes(needle));
  });
};

function titleRank(requestName: string, candidate: GameIdentityCandidate): [number, string] {
  const query = matchText(requestName);
  const canonical = matchText(candidate.canonical_title);
  const aliases = [...candidate.alternative_titles, ...candidate.localized_titles].map(matchText);
  if (canonical === query) return [0, "Exact canonical-title match."];
  if (aliases.includes(query)) return [1, "Exact alternative or localized-title match."];
  if (canonical.startsWith(query)) return [2, "Canonical title begins with the requested name."];
  if (aliases.some((alias) => alias.startsWith(query))) {
    return [3, "An alternative or localized title begins with the requested name."];
  }
  if (canonical.includes(query)) return [4, "Requested name appears in the canonical title."];
  if (aliases.some((alias) => alias.includes(query))) {
    return [5, "Requested name appears in an alternative or localized title."];
  }
  return [6, "Returned by the provider name search."];
}

function selectionPayload(
  request: GameIdentityResolveRequest,
  sourceGameId: number,
  selectionRevision: number
): string {
  return JSON.stringify(request.mode === "name" ? [
    "v1", "name", request.game_name, request.platform ?? null, request.region ?? null,
    request.language ?? null, request.release_or_edition ?? null, selectionRevision,
    sourceGameId
  ] : ["v1", "igdb_id", request.igdb_id, selectionRevision, sourceGameId]);
}

export function gameIdentityCandidateId(
  request: GameIdentityResolveRequest,
  sourceGameId: number,
  selectionRevision = 0
): string {
  let hash = 0xcbf29ce484222325n;
  for (const byte of new TextEncoder().encode(
    selectionPayload(request, sourceGameId, selectionRevision)
  )) {
    hash ^= BigInt(byte);
    hash = BigInt.asUintN(64, hash * 0x100000001b3n);
  }
  return `idc-${hash.toString(16).padStart(16, "0").slice(0, 12)}`;
}

function localEntityRank(candidate: GameIdentityCandidate): number {
  if (candidate.entity_class === "main/base game") return 0;
  if (candidate.entity_class !== "unknown") return 1;
  return candidate.ambiguity_notes.some((note) =>
    PROVIDER_MAIN_PRIORITY_NOTES.has(note)) ? 0 : 2;
}

export function rankGameIdentityCandidates(
  request: GameIdentityResolveRequest,
  candidates: GameIdentityCandidate[],
  selectionRevision = 0
): GameIdentityCandidate[] {
  const ranked = candidates.map((candidate) => {
    const reasons: string[] = [];
    let title = 0;
    let platformMatch = false;
    let regionMatch = false;
    let releaseMatch = false;
    if (request.mode === "name") {
      const [rank, reason] = titleRank(request.game_name, candidate);
      title = rank;
      reasons.push(reason);
      platformMatch = containsHint(request.platform, candidate.platforms);
      regionMatch = containsHint(request.region, candidate.release_context.releases
        .flatMap((release) => release.region ? [release.region] : []));
      releaseMatch = containsHint(request.release_or_edition, [
        candidate.version_or_parent_context.version_title ?? "",
        candidate.version_or_parent_context.version_parent?.name ?? "",
        candidate.version_or_parent_context.parent_game?.name ?? "",
        ...candidate.release_context.releases.map((release) => release.human ?? "")
      ]);
      if (platformMatch) reasons.push("Platform hint matches provider identity metadata.");
      if (regionMatch) reasons.push("Region hint matches provider release metadata.");
      if (releaseMatch) reasons.push("Release or edition hint matches provider identity metadata.");
    } else reasons.push("Exact IGDB ID requested; confirmation is still required.");
    const entityRank = localEntityRank(candidate);
    return {
      candidate: {
        ...candidate,
        candidate_id: gameIdentityCandidateId(
          request, candidate.source_game_id, selectionRevision
        ),
        match_reasons: reasons,
        ambiguity_notes: [...candidate.ambiguity_notes]
      },
      key: [
        title, platformMatch ? 0 : 1, regionMatch ? 0 : 1,
        releaseMatch ? 0 : 1, entityRank, candidate.source_game_id
      ]
    };
  }).sort((left, right) => {
    for (let index = 0; index < left.key.length; index += 1) {
      const difference = left.key[index]! - right.key[index]!;
      if (difference !== 0) return difference;
    }
    return 0;
  }).slice(0, IDENTITY_MAX_FINAL_CANDIDATES).map(({ candidate }) => candidate);
  const selectionIds = ranked.map((candidate) => candidate.candidate_id);
  if (new Set(selectionIds).size !== selectionIds.length) {
    throw new Error("Deterministic identity selection ID collision.");
  }
  return ranked;
}
